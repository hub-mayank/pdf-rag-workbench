import argparse

from rag_engine.config import get_settings
from rag_engine.ingestion import PDFDocumentProcessor
from rag_engine.metrics import RetrievalEvaluator


def cmd_ingest() -> None:
    settings = get_settings()
    processor = PDFDocumentProcessor(settings)
    pages, _, chunks = processor.run_all()
    print(f"Extracted {len(pages)} pages -> {len(chunks)} chunks.")

    from rag_engine.store import VectorIndex

    index = VectorIndex(settings)
    count = index.rebuild(chunks)
    print(f"Indexed {count} chunks into ChromaDB ({settings.chroma_dir}).")


def cmd_chat() -> None:
    settings = get_settings()
    from rag_engine.generator import GroundedResponder

    responder = GroundedResponder(settings=settings)
    print("\n===== PDF RAG CHATBOT =====")
    print("Type 'exit' to stop.\n")

    while True:
        question = input("You: ").strip()
        if question.lower() in {"exit", "quit"}:
            print("Chatbot closed.")
            break
        if not question:
            continue
        try:
            print("\nBot:", responder.answer(question))
        except Exception as err:
            print(f"Retrieval failed ({type(err).__name__}). Check the index and model installation.")
        print("\n" + "-" * 55)


def cmd_eval(k: int) -> None:
    settings = get_settings()
    evaluator = RetrievalEvaluator(settings)
    report = evaluator.evaluate(k=k)

    for row in report["rows"]:
        print(f"Question: {row['question']}")
        print(f"Retrieved (top {k}): {row['retrieved_ids']}")
        print(f"Relevant: {row['relevant_ids']}")
        print(f"Hit@{k}: {row['hit']}\n")

    print("========== HIT RATE EVALUATION ==========")
    print(f"Total questions: {report['total']}")
    print(f"Successful hits: {report['hits']}")
    print(f"Hit Rate@{k}: {report['hit_rate']:.2f} ({report['hit_rate'] * 100:.2f}%)")


def cmd_serve() -> None:
    import uvicorn
    from server import app

    settings = get_settings()
    uvicorn.run(app, host=settings.host, port=settings.port)


def main() -> None:
    parser = argparse.ArgumentParser(description="evidlens · PDF RAG Workbench CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ingest", help="Extract, clean, chunk, and index documents/sample.pdf")
    sub.add_parser("chat", help="Start interactive CLI chatbot")
    eval_parser = sub.add_parser("eval", help="Run Hit Rate@K retrieval evaluation")
    eval_parser.add_argument("--k", type=int, default=5, help="Top-K cutoff (default: 5)")
    sub.add_parser("serve", help="Start the FastAPI visual workbench")

    args = parser.parse_args()
    if args.command == "ingest":
        cmd_ingest()
    elif args.command == "chat":
        cmd_chat()
    elif args.command == "eval":
        cmd_eval(args.k)
    elif args.command == "serve":
        cmd_serve()


if __name__ == "__main__":
    main()

