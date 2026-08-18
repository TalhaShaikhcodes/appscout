from fast_researcher import build_fast_research_agent


def main():
    client, chat = build_fast_research_agent()

    print("\nFast researcher session is working.")

    _ = client
    _ = chat


if __name__ == "__main__":
    main()