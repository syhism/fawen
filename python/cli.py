import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.config import CORPUS_PATH, TOP_K_DEFAULT, DEFAULT_MODE
from backend.knowledge_base import KnowledgeBase
from backend.retriever import BM25Retriever, TopicInferrer, HybridRetriever


COLOR_GREEN = "\033[92m"
COLOR_BLUE = "\033[94m"
COLOR_YELLOW = "\033[93m"
COLOR_CYAN = "\033[96m"
COLOR_RED = "\033[91m"
COLOR_RESET = "\033[0m"
COLOR_BOLD = "\033[1m"


def print_banner():
    print(f"{COLOR_BLUE}{COLOR_BOLD}")
    print("\u2554\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2557")
    print("\u2551        \u6cd5\u95ee (FaWen) \u2014 \u6cd5\u5f8b\u95ee\u7b54\u7cfb\u7edf        \u2551")
    print("\u2551     \u57fa\u4e8e 436 \u90e8\u4e2d\u56fd\u6cd5\u5f8b\u6cd5\u89c4\u7684\u95ee\u7b54\u52a9\u624b      \u2551")
    print("\u255a\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u2550\u255d")
    print(f"{COLOR_RESET}")


def print_result(extracted, elapsed_ms, inferred_topic):
    print(f"\n{COLOR_BOLD}\U0001f4cb \u7b54\u6848:{COLOR_RESET}")
    print(f"  {COLOR_GREEN}{extracted['answer']}{COLOR_RESET}")

    source = extracted.get("source")
    if source:
        print(f"\n{COLOR_BOLD}\U0001f4d6 \u6cd5\u5f8b\u51fa\u5904:{COLOR_RESET}")
        print(f"  {COLOR_YELLOW}{source['law_name']}{COLOR_RESET}")
        if source["article"]:
            print(f"  {source['article']}")
        if source["chapter"]:
            print(f"  {source['chapter']}")
        print(f"  \u5c42\u7ea7: {source['level']}  |  \u4e3b\u9898: {source['topic']}  |  \u5e74\u4efd: {source['year']}")

    refs = extracted.get("references", [])
    if refs:
        print(f"\n{COLOR_BOLD}\U0001f4da \u76f8\u5173\u6cd5\u6761:{COLOR_RESET}")
        for i, ref in enumerate(refs, 1):
            print(f"  {i}. {ref['law_name']}")
            if ref["article"]:
                print(f"     {ref['article']}: {ref['text_snippet'][:100]}...")

    print(f"\n{COLOR_CYAN}\u7f6e\u4fe1\u5ea6: {extracted['confidence']:.0%}  |  \u63a8\u65ad\u4e3b\u9898: {inferred_topic or '\u672a\u8bc6\u522b'}  |  \u8017\u65f6: {elapsed_ms:.1f}ms{COLOR_RESET}")


def main():
    parser = argparse.ArgumentParser(description="\u6cd5\u95ee FaWen CLI")
    parser.add_argument("--mode", choices=["bm25", "dense", "hybrid"],
                        default=DEFAULT_MODE, help="\u68c0\u7d22\u6a21\u5f0f (default: %(default)s)")
    args = parser.parse_args()

    print_banner()

    print(f"{COLOR_CYAN}\u52a0\u8f7d\u77e5\u8bc6\u5e93...{COLOR_RESET}")
    kb = KnowledgeBase(CORPUS_PATH)
    kb.load()
    print(f"\u5df2\u52a0\u8f7d {len(kb.chunks)} \u6761\u6cd5\u89c4\u6bb5\u843d")

    print(f"\u6784\u5efa BM25 \u7d22\u5f15...")
    bm25 = BM25Retriever(kb)
    bm25._build_index()
    print(f"\u7d22\u5f15\u6784\u5efa\u5b8c\u6210 ({len(bm25.idf)} \u4e2a\u8bcd\u6761)")

    dense_retriever = None
    if args.mode in ("dense", "hybrid"):
        try:
            from backend.encoders import SentenceEncoder
            from backend.faiss_index import FAISSIndex
            from backend.retriever import DenseRetriever, build_dense_index

            print(f"\u52a0\u8f7d SentenceEncoder...")
            encoder = SentenceEncoder()
            faiss_index = FAISSIndex()
            faiss_index = build_dense_index(kb, encoder, faiss_index)
            dense_retriever = DenseRetriever(kb, encoder, faiss_index)
            print(f"\u5bc6\u96c6\u68c0\u7d22\u5df2\u542f\u7528 ({args.mode})")
        except Exception as e:
            print(f"{COLOR_RED}\u5bc6\u96c6\u68c0\u7d22\u521d\u59cb\u5316\u5931\u8d25: {e}{COLOR_RESET}")
            print(f"{COLOR_YELLOW}\u964d\u7ea7\u4e3a BM25 \u6a21\u5f0f{COLOR_RESET}")
            args.mode = "bm25"

    retriever = HybridRetriever(kb, bm25, dense_retriever)

    from backend.reader import ReaderManager
    reader_manager = ReaderManager()
    topic_inferrer = TopicInferrer()
    topic_inferrer.set_kb(kb)

    print(f"\n\u8f93\u5165\u95ee\u9898\u5f00\u59cb\u67e5\u8be2\uff0c\u8f93\u5165 {COLOR_YELLOW}:help{COLOR_RESET} \u67e5\u770b\u547d\u4ee4\u5217\u8868")
    print(f"\u5f53\u524d\u6a21\u5f0f: {COLOR_BOLD}{args.mode}{COLOR_RESET}\n")

    while True:
        try:
            raw = input(f"{COLOR_BOLD}\u6cd5\u95ee> {COLOR_RESET}").strip()
        except (EOFError, KeyboardInterrupt):
            print(f"\n{COLOR_CYAN}\u518d\u89c1\uff01{COLOR_RESET}")
            break

        if not raw:
            continue

        if raw.startswith(":"):
            cmd = raw[1:].strip().lower()
            if cmd == "exit" or cmd == "quit":
                print(f"{COLOR_CYAN}\u518d\u89c1\uff01{COLOR_RESET}")
                break
            elif cmd == "help":
                print(f"{COLOR_BOLD}\u53ef\u7528\u547d\u4ee4:{COLOR_RESET}")
                print(f"  {COLOR_YELLOW}:help{COLOR_RESET}    - \u663e\u793a\u5e2e\u52a9")
                print(f"  {COLOR_YELLOW}:topics{COLOR_RESET}  - \u5217\u51fa\u6240\u6709\u4e3b\u9898")
                print(f"  {COLOR_YELLOW}:stats{COLOR_RESET}   - \u663e\u793a\u77e5\u8bc6\u5e93\u7edf\u8ba1")
                print(f"  {COLOR_YELLOW}:mode{COLOR_RESET}   - \u5207\u6362\u68c0\u7d22\u6a21\u5f0f (bm25/dense/hybrid)")
                print(f"  {COLOR_YELLOW}:exit{COLOR_RESET}    - \u9000\u51fa")
                print()
                print(f"\u67e5\u8be2\u683c\u5f0f: {COLOR_BOLD}<\u95ee\u9898> [--topic <\u4e3b\u9898>] [--top-k <\u6570\u91cf>]{COLOR_RESET}")
                continue
            elif cmd == "topics":
                topics = kb.get_topics()
                for t, c in topics.items():
                    print(f"  {t}: {c} chunks")
                continue
            elif cmd == "stats":
                s = kb.get_stats()
                print(f"\u603b\u6cd5\u89c4\u6570: {s['total_laws']}")
                print(f"\u603b\u6bb5\u843d\u6570: {s['total_chunks']}")
                print(f"\u5c42\u7ea7\u5206\u5e03: {s['levels']}")
                continue
            elif cmd.startswith("mode"):
                parts = cmd.split()
                if len(parts) >= 2 and parts[1] in ("bm25", "dense", "hybrid"):
                    new_mode = parts[1]
                    if new_mode in ("dense", "hybrid") and dense_retriever is None:
                        print(f"{COLOR_RED}\u5bc6\u96c6\u68c0\u7d22\u4e0d\u53ef\u7528\uff0c\u4ec5\u652f\u6301 bm25 \u6a21\u5f0f{COLOR_RESET}")
                    else:
                        args.mode = new_mode
                        print(f"{COLOR_GREEN}\u5df2\u5207\u6362\u4e3a: {new_mode}{COLOR_RESET}")
                else:
                    print(f"{COLOR_YELLOW}\u5f53\u524d\u6a21\u5f0f: {args.mode}  |  \u53ef\u7528: bm25, dense, hybrid{COLOR_RESET}")
                continue
            else:
                print(f"{COLOR_RED}\u672a\u77e5\u547d\u4ee4: {raw}{COLOR_RESET}")
                continue

        import time
        t0 = time.perf_counter()

        query = raw
        topic_filter = None
        top_k = TOP_K_DEFAULT

        if " --topic " in query:
            parts = query.split(" --topic ")
            query = parts[0]
            topic_filter = parts[1].split(" ")[0]
        if " --top-k " in query:
            parts = query.split(" --top-k ")
            query = parts[0]
            try:
                top_k = int(parts[1].split(" ")[0])
            except ValueError:
                pass

        inferred_topics = topic_inferrer.infer(query)
        inferred_topic = inferred_topics[0] if inferred_topics else ""
        effective_topic = topic_filter or inferred_topic or None

        results = retriever.search(
            query, top_k=top_k,
            topic_filter=effective_topic,
            mode=args.mode,
        )
        extracted = reader_manager.extract(query, results, reader_mode="rule")

        elapsed = (time.perf_counter() - t0) * 1000
        print_result(extracted, elapsed, inferred_topic)


if __name__ == "__main__":
    main()
