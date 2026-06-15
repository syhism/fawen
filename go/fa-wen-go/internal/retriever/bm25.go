package retriever

import (
	"math"
	"sort"
	"strings"
	"sync"

	"fa-wen-go/internal/knowledge"
	"fa-wen-go/internal/models"

	"github.com/go-ego/gse"
)

const (
	bm25K1 = 1.5
	bm25B  = 0.75
	rrfK   = 60
)

// BM25Retriever implements BM25 keyword search with pre-computed term frequencies.
// This avoids the O(n*tokenize) per-query overhead by pre-computing all document TFs.
type BM25Retriever struct {
	kb        *knowledge.KnowledgeBase
	seg       gse.Segmenter
	idf       map[string]float64          // token -> IDF score
	docTFs    []map[string]int            // doc index -> token -> term frequency
	docLens   []int                       // doc index -> token count
	avgdl     float64                     // average document length
	stopWords map[string]struct{}
	mu        sync.RWMutex
	built     bool
}

// NewBM25 creates a new BM25 retriever.
func NewBM25(kb *knowledge.KnowledgeBase) *BM25Retriever {
	seg, _ := gse.New()
	b := &BM25Retriever{
		kb:        kb,
		seg:       seg,
		idf:       make(map[string]float64),
		stopWords: makeStopWords(),
	}
	return b
}

// BuildIndex pre-computes document TFs and IDFs.
// Call once after knowledge base is loaded.
func (b *BM25Retriever) BuildIndex() {
	b.mu.Lock()
	defer b.mu.Unlock()

	chunks := b.kb.AllChunks()
	n := len(chunks)
	if n == 0 {
		return
	}

	// Pre-compute term frequencies for every document
	b.docTFs = make([]map[string]int, n)
	b.docLens = make([]int, n)
	docFreq := make(map[string]int) // token -> how many documents contain it
	var totalLen int

	for i, chunk := range chunks {
		tokens := b.tokenize(chunk.Text)
		tf := make(map[string]int)
		for _, t := range tokens {
			tf[t]++
		}
		b.docTFs[i] = tf
		b.docLens[i] = len(tokens)
		totalLen += len(tokens)

		// Count document frequency (each token counted once per doc)
		seen := make(map[string]struct{})
		for t := range tf {
			if _, ok := seen[t]; !ok {
				docFreq[t]++
				seen[t] = struct{}{}
			}
		}
	}

	b.avgdl = float64(totalLen) / float64(n)
	if b.avgdl < 1 {
		b.avgdl = 1
	}

	// Compute IDF
	for token, df := range docFreq {
		b.idf[token] = math.Log((float64(n)-float64(df)+0.5)/(float64(df)+0.5) + 1.0)
	}

	b.built = true
}

// Search performs BM25 retrieval with optional topic/level filtering.
func (b *BM25Retriever) Search(query string, topK int, topicFilter, levelFilter string) []models.SearchResult {
	b.mu.RLock()
	defer b.mu.RUnlock()

	if !b.built {
		return nil
	}

	// Expand query with synonyms
	query = expandQuery(query)
	queryTokens := b.tokenize(query)

	// Compute query TF
	qtf := make(map[string]int)
	for _, t := range queryTokens {
		qtf[t]++
	}

	// Determine candidate indices
	candidateIndices := b.filterCandidates(topicFilter, levelFilter)

	type scored struct {
		idx   int
		score float64
	}

	var results []scored
	for _, idx := range candidateIndices {
		score := b.scoreOne(queryTokens, qtf, idx)
		if score > 0 {
			results = append(results, scored{idx, score})
		}
	}

	// Sort by score descending
	sort.Slice(results, func(i, j int) bool {
		return results[i].score > results[j].score
	})

	// Take top-K
	if topK <= 0 {
		topK = 5
	}
	if len(results) > topK {
		results = results[:topK]
	}

	chunks := b.kb.AllChunks()
	var final []models.SearchResult
	for _, r := range results {
		final = append(final, models.SearchResult{
			Chunk: chunks[r.idx],
			Score: r.score,
			Mode:  "bm25",
		})
	}
	return final
}

// scoreOne computes BM25 score for a single document using pre-computed TF.
func (b *BM25Retriever) scoreOne(queryTokens []string, qtf map[string]int, docIdx int) float64 {
	tf := b.docTFs[docIdx]
	docLen := b.docLens[docIdx]

	var score float64
	for _, token := range queryTokens {
		idf, ok := b.idf[token]
		if !ok {
			continue
		}
		f := float64(tf[token])
		if f == 0 {
			continue
		}
		denominator := f + bm25K1*(1-bm25B+bm25B*float64(docLen)/b.avgdl)
		score += idf * (f * (bm25K1 + 1)) / denominator
	}
	return score
}

func (b *BM25Retriever) filterCandidates(topic, level string) []int {
	chunks := b.kb.AllChunks()
	all := make([]int, len(chunks))
	for i := range chunks {
		all[i] = i
	}

	if topic == "" && level == "" {
		return all
	}

	// If both filters, intersect
	if topic != "" && level != "" {
		topicIdx := b.kb.FilterByTopic(topic)
		levelIdx := b.kb.FilterByLevel(level)
		return intersect(topicIdx, levelIdx)
	}
	if topic != "" {
		return b.kb.FilterByTopic(topic)
	}
	return b.kb.FilterByLevel(level)
}

func (b *BM25Retriever) tokenize(text string) []string {
	words := b.seg.Cut(text, true)
	var result []string
	for _, w := range words {
		w = strings.TrimSpace(w)
		if len(w) < 2 {
			continue
		}
		if _, stop := b.stopWords[w]; stop {
			continue
		}
		result = append(result, w)
	}
	return result
}

// IsBuilt returns whether the index has been built.
func (b *BM25Retriever) IsBuilt() bool {
	b.mu.RLock()
	defer b.mu.RUnlock()
	return b.built
}

// IDFCount returns the number of terms in the IDF vocabulary.
func (b *BM25Retriever) IDFCount() int {
	b.mu.RLock()
	defer b.mu.RUnlock()
	return len(b.idf)
}

// GetIDFMap returns the full IDF map (read-only reference).
func (b *BM25Retriever) GetIDFMap() map[string]float64 {
	b.mu.RLock()
	defer b.mu.RUnlock()
	return b.idf
}

// --- Topic Inference ---

// TopicKeywordMap maps query keywords to legal topic names.
var TopicKeywordMap = map[string]string{
	"污染": "环境保护", "排放": "环境保护", "废水": "环境保护", "废气": "环境保护",
	"噪声": "环境保护", "环保": "环境保护", "生态": "环境保护", "碳排放": "环境保护",
	"道路": "交通管理", "交通": "交通管理", "车辆": "交通管理", "驾驶": "交通管理",
	"停车": "交通管理", "公路": "交通管理", "运输": "交通管理",
	"农药": "农业", "种子": "农业", "畜牧": "农业", "养殖": "农业",
	"渔业": "农业", "动物": "农业", "防疫": "农业", "农产品": "农业",
	"水": "水务管理", "排水": "水务管理", "供水": "水务管理", "防汛": "水务管理",
	"河道": "水务管理", "湖泊": "水务管理", "水库": "水务管理",
	"房屋": "房屋管理", "住房": "房屋管理", "租房": "房屋管理", "买房": "房屋管理",
	"房产": "房屋管理", "征收": "房屋管理", "拆迁": "房屋管理", "公积金": "房屋管理",
	"食品": "食品药品管理", "药品": "食品药品管理", "餐饮": "食品药品管理",
	"食堂": "食品药品管理", "保健品": "食品药品管理", "食品安全": "食品药品管理",
	"垃圾": "市容环境卫生管理", "市容": "市容环境卫生管理", "环卫": "市容环境卫生管理",
	"违建": "市容环境卫生管理",
	"土地": "土地管理", "耕地": "土地管理", "征地": "土地管理",
	"宅基地": "土地管理", "不动产": "土地管理",
	"森林": "林业管理", "林业": "林业管理", "林木": "林业管理", "植树": "林业管理",
	"处罚": "行政执法与监督", "执法": "行政执法与监督", "复议": "行政执法与监督",
	"诉讼": "行政执法与监督", "许可": "行政执法与监督", "强制": "行政执法与监督",
	"文化": "文化市场管理", "出版": "文化市场管理", "娱乐": "文化市场管理",
	"演出": "文化市场管理", "文物": "文化市场管理",
	"规划": "城乡规划管理", "城乡": "城乡规划管理", "建筑": "城乡规划管理",
	"施工": "城乡规划管理", "装修": "城乡规划管理",
	"市场": "市场监管", "工商": "市场监管", "经营": "市场监管", "注册": "市场监管",
	"执照": "市场监管", "企业": "市场监管",
	"城市管理": "城市管理", "养犬": "城市管理", "养狗": "城市管理",
	"犬": "城市管理", "占道": "城市管理", "城管": "城市管理",
	"燃气": "市政工程", "管道": "市政工程", "供热": "市政工程", "市政": "市政工程",
	"物业": "物业管理", "小区": "物业管理", "业主": "物业管理",
	"绿化": "绿化管理", "公园": "绿化管理", "绿地": "绿化管理", "园林": "绿化管理",
	"能源": "能源管道安全管理", "电力": "能源管道安全管理", "石油": "能源管道安全管理",
	"身份证": "身份证管理", "户籍": "身份证管理", "户口": "身份证管理",
	"数据": "数据环境保护管理", "信息": "数据环境保护管理", "网络安全": "网络安全",
	"消防": "消防安全管理", "火灾": "消防安全管理",
	"特种设备": "空调设备安装使用管理", "电梯": "空调设备安装使用管理",
	"安全生产": "安全生产", "安全": "安全生产",
}

var querySynonymMap = map[string][]string{
	"养狗":    {"养犬", "犬只"},
	"遛狗":    {"携带犬只"},
	"狗":     {"犬", "犬只"},
	"开车":    {"驾驶", "行驶"},
	"买房":    {"购买住房", "商品房"},
	"租房":    {"房屋租赁", "租赁住房"},
	"公司":    {"企业", "法人"},
	"办证":    {"登记", "许可"},
	"罚款":    {"处罚", "罚款金额"},
	"上班":    {"劳动", "工作"},
	"辞退":    {"解除劳动关系", "解雇"},
	"医院":    {"医疗机构", "诊疗"},
	"饭店":    {"餐饮服务", "食品经营"},
	"装修":    {"住宅装修", "装饰装修"},
	"卖房":    {"出售住房", "房屋买卖"},
	"物业":    {"物业管理", "物业服务"},
	"快递":    {"邮政", "快递服务"},
	"疫苗":    {"预防接种", "免疫"},
	"网络":    {"互联网", "在线"},
	"手机":    {"移动电话", "通讯"},
	"合同":    {"协议", "约定"},
	"钱":     {"资金", "费用", "款项"},
	"车":     {"车辆", "机动车", "非机动车"},
	"房子":    {"房屋", "住房", "房产"},
	"捕鱼":    {"捕捞", "渔业"},
	"砍树":    {"采伐", "林木采伐"},
	"杀猪":    {"屠宰", "生猪屠宰"},
	"盖房":    {"建造房屋", "建房"},
	"垃圾堆":   {"垃圾堆放", "废弃物"},
	"烧秸秆":   {"秸秆焚烧", "秸秆禁烧"},
	"酒驾":    {"饮酒后驾驶", "醉酒驾驶"},
	"小偷":    {"盗窃", "偷窃"},
	"打架":    {"殴打", "斗殴"},
	"上访":    {"信访", "投诉"},
	"辞职":    {"解除劳动合同", "离职"},
	"加班费":   {"加班工资", "延长工作时间工资"},
	"五险一金":  {"社会保险", "住房公积金"},
	"产假":    {"生育假", "产期"},
	"工伤":    {"因工受伤", "工伤保险"},
	"退休":    {"养老", "退休金", "养老金"},
	"离婚":    {"解除婚姻关系", "协议离婚"},
	"继承":    {"遗产", "法定继承"},
	"商标":    {"注册商标", "商标专用权"},
	"专利":    {"专利权", "发明"},
	"贷款":    {"借款", "信贷"},
	"保险":    {"投保", "理赔"},
	"税":     {"税收", "税务"},
	"发票":    {"税务发票", "增值税发票"},
	"环境":    {"生态环境", "环境质量"},
	"教育":    {"义务教育", "学校"},
	"医院看病":  {"医疗", "就诊"},
	"疫情":    {"传染病", "突发公共卫生事件"},
}

// InferTopic maps a query to its most likely legal topic(s).
// Uses keyword length-weighted scoring for more specific matches.
func InferTopic(query string) []string {
	topicScores := make(map[string]float64)
	for keyword, topic := range TopicKeywordMap {
		if strings.Contains(query, keyword) {
			// Longer keyword matches get higher weight
			topicScores[topic] += float64(len([]rune(keyword)))
		}
	}

	type entry struct {
		topic string
		score float64
	}
	var entries []entry
	for t, c := range topicScores {
		entries = append(entries, entry{t, c})
	}
	// Sort by score descending, then topic name ascending (deterministic)
	sort.Slice(entries, func(i, j int) bool {
		if entries[i].score != entries[j].score {
			return entries[i].score > entries[j].score
		}
		return entries[i].topic < entries[j].topic
	})

	topics := make([]string, len(entries))
	for i, e := range entries {
		topics[i] = e.topic
	}
	return topics
}

// expandQuery adds legal synonyms to improve BM25 recall.
func expandQuery(query string) string {
	var expansions []string
	for keyword, synonyms := range querySynonymMap {
		if strings.Contains(query, keyword) {
			expansions = append(expansions, synonyms...)
		}
	}
	// De-duplicate
	seen := make(map[string]struct{})
	var unique []string
	for _, e := range expansions {
		if _, ok := seen[e]; !ok {
			unique = append(unique, e)
			seen[e] = struct{}{}
		}
	}
	if len(unique) > 0 {
		return query + " " + strings.Join(unique, " ")
	}
	return query
}

func makeStopWords() map[string]struct{} {
	words := []string{
		"的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一",
		"一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
		"没有", "看", "好", "自己", "这", "他", "她", "它", "们", "那", "些",
		"所", "为", "所以", "因为", "但是", "然而", "而且", "虽然", "如果",
		"可以", "这个", "那个", "什么", "怎么", "怎么样", "如何", "为什么",
		"吗", "呢", "啊", "吧", "哦", "嗯", "呀", "哇", "哈", "嘛", "呗",
		"之", "其", "与", "及", "或", "但", "而", "且", "从", "对", "被",
		"把", "向", "以", "将", "于", "由", "并", "则", "又", "还", "已",
		"更", "才", "能", "能够", "可能", "应该", "必须", "需要", "可",
		"应", "该", "需", "须", "据", "按照", "根据", "依照",
		"规定", "有关", "相关", "进行", "为了", "关于", "对于", "通过",
		"予以", "给予", "不得", "禁止", "允许", "应当",
		"本法", "条例", "办法", "本", "下列",
		"以下", "以上", "其他", "其中", "包括", "或者", "以及", "及其", "等",
		"各", "某", "该", "此", "前", "后", "中", "内", "外", "间",
		"来", "去", "做", "作", "使", "让", "受", "经", "经过",
		"统一", "各级", "部门", "单位", "政府", "机构",
		"法律", "法规", "规章", "制度", "标准", "规范",
		"自", "起", "日", "年", "月", "时", "分",
		"条", "款", "项", "目", "章", "节", "编", "总则", "附则",
		"请问", "问", "哪", "哪些", "何处", "何时",
		"谢谢", "请", "麻烦", "帮", "帮忙", "想", "想知道",
		"请问一下", "一下", "一点", "一些", "多少", "几",
		"现在", "之前", "之后", "以前", "以后", "当前",
		"第", "号", "共", "特", "制定", "发布", "施行", "执行",
	}
	m := make(map[string]struct{}, len(words))
	for _, w := range words {
		m[w] = struct{}{}
	}
	return m
}

// intersect returns the intersection of two sorted slices.
func intersect(a, b []int) []int {
	set := make(map[int]bool, len(b))
	for _, v := range b {
		set[v] = true
	}
	var result []int
	for _, v := range a {
		if set[v] {
			result = append(result, v)
		}
	}
	return result
}
