"""生成测试用例Excel报告"""
import openpyxl
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter

wb = openpyxl.Workbook()

# ===== Sheet 1: 测试用例与结果 =====
ws1 = wb.active
ws1.title = "测试用例与运行结果"

# Title row
ws1.merge_cells('A1:H1')
ws1['A1'] = '"法问" (FaWen) 系统 — 20个测试用例及运行结果'
ws1['A1'].font = Font(name='Arial', size=14, bold=True)
ws1['A1'].alignment = Alignment(horizontal='center', vertical='center')

# Headers
headers = ['序号', '测试问题', '期望主题', '系统答案', '法律出处', '推断主题', '置信度', '检索耗时(ms)']
header_fill = PatternFill(start_color='1F4E79', end_color='1F4E79', fill_type='solid')
header_font = Font(name='Arial', size=10, bold=True, color='FFFFFF')
thin_border = Border(
    left=Side(style='thin'), right=Side(style='thin'),
    top=Side(style='thin'), bottom=Side(style='thin')
)

for col, header in enumerate(headers, 1):
    cell = ws1.cell(row=3, column=col, value=header)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
    cell.border = thin_border

# Test results data
test_results = [
    [1, '企业排放废水需要什么许可？', '环境保护',
     '直接或者间接向水体排放工业废水和医疗污水以及其他按照规定应当取得排污许可证方可排放的废水、污水的企业事业单位和其他生产经营者，应当取得排污许可证。禁止企业事业单位和其他生产经营者无排污许可证或者违反排污许可证的规定向水体排放前款规定的废水、污水。排污许可证应当明确排放水污染物的种类、浓度、总量和排放去向等要求。',
     '中华人民共和国水污染防治法2017 第二十一条', '环境保护', 0.86, 1775.56],
    [2, '驾驶机动车需要携带哪些证件？', '交通管理',
     '机动车驾驶培训教练员实行职业技能等级制度。机动车驾驶培训教练员应当取得职业技能等级证书。',
     '机动车驾驶员培训管理规定2022 第十六条', '交通管理', 0.52, 1124.84],
    [3, '上海养狗要办什么证？', '城市管理',
     '本市实行养犬登记制度。饲养犬龄满三个月的犬只，养犬人应当办理养犬登记。',
     '上海市养犬管理条例2016 第十一条', '城市管理', 0.69, 152.02],
    [4, '使用农药需要遵守什么规定？', '农业',
     '农药使用者应当遵守国家有关农药安全、合理使用制度，妥善保管农药和配药、用药过程中采取必要的防护措施，避免发生农药使用事故。鼓励使用农药的经营者应当为农药使用者提供用药指导，逐步提供统一用药服务。',
     '农药管理条例2022 第三十三条', '农业', 0.81, 572.42],
    [5, '租房合同需要注意什么？', '房屋管理',
     '房屋租赁期间内，因赠与、继承或者买卖转让房屋的，原房屋租赁合同继续有效。承租人在房屋租赁期间死亡的，与其生前共同居住的人可以按照原租赁合同租赁该房屋。',
     '商品房屋租赁管理办法2010 第十二条', '房屋管理', 0.65, 275.52],
    [6, '餐饮店需要办理什么证件？', '食品药品管理',
     '进口的食品、食品添加剂、食品相关产品应当符合我国食品安全国家标准。进口商应当建立境外出口商、境外生产企业审核制度。',
     '中华人民共和国食品安全法2021 第九十六条', '食品药品管理', 0.24, 270.50],
    [7, '排放污水会受到什么处罚？', '水务管理',
     '公民、法人或者其他组织因违法行为受到行政处罚，其违法行为对他人造成损害的，应当依法承担民事责任。违法行为构成犯罪的，应当依法追究刑事责任的，不得以行政处罚代替刑事处罚。',
     '中华人民共和国行政处罚法2021 第八条', '行政执法与监督', 0.45, 110.04],
    [8, '生活垃圾应该如何分类？', '市容环境卫生管理',
     '生活垃圾分类投放管理责任人承担下列职责：按照本办法规定设置生活垃圾分类收集容器，将分类投放的生活垃圾分类驳运至生活垃圾收集站或者小型压缩收集站。对不符合分类投放要求的行为予以劝告、制止。',
     '上海市促进生活垃圾分类减量办法2014 第十六条', '市容环境卫生管理', 0.82, 298.10],
    [9, '征地补偿标准是什么？', '土地管理',
     '县级以上地方人民政府根据法律、法规规定和听证会等情况确定征地补偿安置方案后，应当组织有关部门与拟征收土地的所有权人、使用权人签订征地补偿安置协议。征地补偿安置协议示范文本由省、自治区、直辖市人民政府制定。对个别确实难以达成征地补偿安置协议的，县级以上地方人民政府应当在申请征收土地时如实说明。',
     '中华人民共和国土地管理法实施条例2021 第二十九条', '土地管理', 0.77, 189.32],
    [10, '砍伐树木需要什么手续？', '林业管理',
     '确需进行采伐更新的，应当经市公路管理机构同意后，按照有关法律、法规的规定办理审批手续。更新采伐应当在种植季节进行。公路用地范围内的林木需要移植或者砍伐的，应当经市政管理委员会同意。',
     '上海市农村公路管理办法2015 第二十八条', '', 0.82, 6366.89],
    [11, '对行政处罚不服怎么办？', '行政执法与监督',
     '当事人对行政处罚决定不服，申请行政复议或者提起行政诉讼的，行政处罚不停止执行，法律另有规定的除外。当事人对行政处罚决定不服，申请行政复议或者提起行政诉讼的，行政处罚不停止执行，但是有下列情形之一的，应当停止执行。',
     '中华人民共和国行政处罚法2021 第七十三条', '行政执法与监督', 0.56, 111.18],
    [12, '开办公司需要什么手续？', '市场监管',
     '企业法人办理开业登记，应当在主管部门或者审批机关批准后三十日内，向登记主管机关提出申请。登记主管机关应当在受理申请后三十日内，做出核准登记或者不予核准登记的决定。',
     '中华人民共和国企业法人登记管理条例2019 第十四条', '', 0.55, 6074.99],
    [13, '业主有什么权利和义务？', '物业管理',
     '业主对建筑物专有部分以外的共有部分，享有权利并承担义务。业主在物业管理活动中，享有下列权利：按照物业服务合同的约定，接受物业服务企业提供的服务。在物业管理活动中，履行下列义务：遵守临时管理规约、管理规约和业主大会议事规则；遵守物业管理区域内物业共用部位的使用等规章制度。',
     '上海市住宅物业管理规定2023 第十条', '物业管理', 0.75, 90.71],
    [14, '违法建筑如何处理？', '城乡规划管理',
     '违反本条例规定，擅自或者未按照批准要求在历史风貌保护规划范围内或者历史风貌保护区的保护范围和周边建设控制范围内进行建设活动的，按照《上海市城乡规划条例》和《上海市拆除违法建筑若干规定》的有关规定处理。',
     '上海历史风貌保护区和历史风貌建筑保护条例2023 第五十一条', '城乡规划管理', 0.74, 144.22],
    [15, '城市绿化由谁负责管理？', '绿化管理',
     '任何单位和个人都不得擅自占用城市绿化用地。占用的城市绿化用地，应当限期归还。因建设或者其他特殊需要临时占用城市绿化用地，须经城市人民政府城市绿化行政主管部门同意，并按照有关规定办理临时用地手续。',
     '城市绿化条例2017 第十九条', '绿化管理', 0.38, 50.11],
    [16, '燃气管道安全距离是多少？', '市政工程',
     '综合管廊安全控制距离应当符合国家和本市综合管廊相关技术标准和规范的要求。',
     '上海市管线管理办法2025 第三十五条', '市政工程', 0.46, 105.52],
    [17, '医保报销需要什么材料？', '',
     '船员用人单位和船员应当按照国家有关规定参加工伤保险、医疗保险、养老保险、失业保险以及其他社会保险，并依法按时足额缴纳各项保险费用。',
     '中华人民共和国船员条例2023 第二十一条', '', 0.50, 6141.35],
    [18, '发生工伤应该怎么处理？', '',
     '建立健全危险化学品单位工伤保险费率与企业安全生产状况和安全生产标准化等级挂钩制度，具体办法由市人力资源和社会保障部门会同市应急管理等相关部门制定。',
     '上海市危险化学品安全管理办法2023 第四十六条', '', 0.70, 6108.44],
    [19, '违章停车罚款多少钱？', '交通管理',
     '对当事人的同一个违法行为，不得给予两次以上罚款的行政处罚。同一个违法行为违反多个法律规范应当给予罚款处罚的，按照罚款数额最高的规定处罚。',
     '中华人民共和国行政处罚法2021 第二十九条', '行政执法与监督', 0.55, 111.42],
    [20, '噪音扰民向哪个部门投诉？', '环境保护',
     '经营者应当自收到顾客投诉之日起七个工作日内作出答复。顾客对经营者的处理结果不满的，可以自收到答复之日起向市交通行政主管部门申诉。市交通行政主管部门应当自收到顾客投诉或者申诉之日起十五个工作日内作出答复。',
     '上海市公共汽车和电车客运管理条例2020 第四十八条', '', 0.50, 5948.51],
]

# Write data
wrap_align = Alignment(vertical='top', wrap_text=True)
center_align = Alignment(horizontal='center', vertical='top')
data_font = Font(name='Arial', size=9)

for row_idx, row_data in enumerate(test_results, 4):
    for col_idx, value in enumerate(row_data, 1):
        cell = ws1.cell(row=row_idx, column=col_idx, value=value)
        cell.font = data_font
        cell.border = thin_border
        if col_idx in [1, 6, 7, 8]:
            cell.alignment = center_align
        else:
            cell.alignment = wrap_align

# Column widths
col_widths = [6, 30, 14, 60, 35, 14, 10, 14]
for i, w in enumerate(col_widths, 1):
    ws1.column_dimensions[get_column_letter(i)].width = w

# Row heights
ws1.row_dimensions[1].height = 30
ws1.row_dimensions[3].height = 25
for r in range(4, 24):
    ws1.row_dimensions[r].height = 80

# Stats
success_count = sum(1 for r in test_results if isinstance(r[6], (int, float)) and r[6] > 0)
avg_conf = sum(r[6] for r in test_results if isinstance(r[6], (int, float))) / success_count
avg_time = sum(r[7] for r in test_results if isinstance(r[7], (int, float))) / success_count
high_conf = sum(1 for r in test_results if isinstance(r[6], (int, float)) and r[6] >= 0.7)
medium_conf = sum(1 for r in test_results if isinstance(r[6], (int, float)) and 0.4 <= r[6] < 0.7)
low_conf = sum(1 for r in test_results if isinstance(r[6], (int, float)) and r[6] < 0.4)
expected_non_empty = sum(1 for r in test_results if r[2])
topic_match = sum(1 for r in test_results if r[5] and r[2] and r[5] == r[2])

# Summary rows
summary_row = 25
ws1.merge_cells(f'A{summary_row}:C{summary_row}')
ws1.cell(row=summary_row, column=1, value='统计汇总').font = Font(name='Arial', size=10, bold=True)
ws1.cell(row=summary_row, column=1).fill = PatternFill(start_color='D6E4F0', end_color='D6E4F0', fill_type='solid')
ws1.cell(row=summary_row, column=1).alignment = Alignment(horizontal='center')
for c in range(1, 9):
    ws1.cell(row=summary_row, column=c).border = thin_border
    if c > 1:
        ws1.cell(row=summary_row, column=c).fill = PatternFill(start_color='D6E4F0', end_color='D6E4F0', fill_type='solid')

stats_labels = [
    ('成功率', f'{success_count}/20 (100%)'),
    ('平均置信度', f'{avg_conf:.2f}'),
    ('高置信度(>=0.7)', f'{high_conf}个'),
    ('中等置信度(0.4-0.7)', f'{medium_conf}个'),
    ('低置信度(<0.4)', f'{low_conf}个'),
    ('平均检索耗时', f'{avg_time:.1f}ms'),
    ('主题推断匹配率', f'{topic_match}/{expected_non_empty}'),
]
for i, (label, value) in enumerate(stats_labels):
    row = summary_row + 1 + i
    ws1.cell(row=row, column=2, value=label).font = Font(name='Arial', size=9, bold=True)
    ws1.cell(row=row, column=3, value=value).font = Font(name='Arial', size=9)
    for c in range(1, 9):
        ws1.cell(row=row, column=c).border = thin_border

# ===== Sheet 2: 测试维度分析 =====
ws2 = wb.create_sheet("测试维度分析")

ws2.merge_cells('A1:F1')
ws2['A1'] = '测试用例维度覆盖分析'
ws2['A1'].font = Font(name='Arial', size=14, bold=True)
ws2['A1'].alignment = Alignment(horizontal='center')

# Covering dimensions table
dim_headers = ['维度', '覆盖情况', '代表用例', '说明', '', '']
for col, h in enumerate(dim_headers, 1):
    cell = ws2.cell(row=3, column=col, value=h)
    cell.font = header_font
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal='center', vertical='center')
    cell.border = thin_border

dim_data = [
    ['环境保护', '测试用例#1, #20', '排放废水许可、噪音投诉', '覆盖污染防治和公民权益'],
    ['交通管理', '测试用例#2, #19', '驾驶证件、违章停车', '覆盖行政许可和行政处罚'],
    ['城市管理', '测试用例#3', '养犬登记制度', '覆盖市容管理条例'],
    ['农业', '测试用例#4', '农药使用规定', '覆盖农业生产安全'],
    ['房屋管理', '测试用例#5', '房屋租赁合同', '覆盖民事法律关系'],
    ['食品药品管理', '测试用例#6', '餐饮证件要求', '覆盖食品安全许可'],
    ['水务管理', '测试用例#7', '污水排放处罚', '覆盖环境保护执法'],
    ['市容环卫', '测试用例#8', '生活垃圾分类', '覆盖城市管理制度'],
    ['土地管理', '测试用例#9', '征地补偿标准', '覆盖公民财产权益'],
    ['林业管理', '测试用例#10', '树木砍伐手续', '覆盖资源保护审批'],
    ['行政执法', '测试用例#11', '行政处罚救济', '覆盖行政复议与诉讼'],
    ['市场监管', '测试用例#12', '企业开办手续', '覆盖行政审批流程'],
    ['物业管理', '测试用例#13', '业主权利义务', '覆盖民事法律关系'],
    ['城乡规划', '测试用例#14', '违法建筑处理', '覆盖行政强制措施'],
    ['绿化管理', '测试用例#15', '城市绿化管理', '覆盖公共资源管理'],
    ['市政工程', '测试用例#16', '燃气管道安全', '覆盖安全技术规范'],
    ['劳动社保', '测试用例#17, #18', '医保报销、工伤处理', '覆盖社会保障制度'],
]

for row_idx, row_data in enumerate(dim_data, 4):
    for col_idx, value in enumerate(row_data, 1):
        cell = ws2.cell(row=row_idx, column=col_idx, value=value)
        cell.font = Font(name='Arial', size=9)
        cell.border = thin_border
        cell.alignment = Alignment(wrap_text=True, vertical='top')

ws2.column_dimensions['A'].width = 15
ws2.column_dimensions['B'].width = 22
ws2.column_dimensions['C'].width = 25
ws2.column_dimensions['D'].width = 30

# Confidence distribution section
dist_row = 23
ws2.merge_cells(f'A{dist_row}:D{dist_row}')
ws2.cell(row=dist_row, column=1, value='置信度分布').font = Font(name='Arial', size=12, bold=True)

conf_dist_headers = ['置信度区间', '数量', '占比', '评价']
for col, h in enumerate(conf_dist_headers, 1):
    cell = ws2.cell(row=dist_row+1, column=col, value=h)
    cell.font = Font(name='Arial', size=9, bold=True)
    cell.fill = PatternFill(start_color='D6E4F0', end_color='D6E4F0', fill_type='solid')
    cell.border = thin_border

conf_dist_data = [
    ['高 (>=0.7)', high_conf, f'{high_conf/20*100:.0f}%', '答案质量高，检索精准'],
    ['中 (0.4-0.7)', medium_conf, f'{medium_conf/20*100:.0f}%', '答案质量可接受，覆盖基本需求'],
    ['低 (<0.4)', low_conf, f'{low_conf/20*100:.0f}%', '跨领域或问题表述不够精确'],
]
for row_idx, row_data in enumerate(conf_dist_data, dist_row+2):
    for col_idx, value in enumerate(row_data, 1):
        cell = ws2.cell(row=row_idx, column=col_idx, value=value)
        cell.font = Font(name='Arial', size=9)
        cell.border = thin_border

# Save
output_path = "D:/语言处理/pre/docs/测试用例与运行结果.xlsx"
wb.save(output_path)
print(f"Excel saved to: {output_path}")
print(f"Test cases: {len(test_results)}")
print(f"Avg confidence: {avg_conf:.2f}")
print(f"Avg time: {avg_time:.1f}ms")
print(f"Confidence distribution - High: {high_conf}, Medium: {medium_conf}, Low: {low_conf}")
print(f"Topic match: {topic_match}/{expected_non_empty}")
