"""Run one agent-declared `pharma-agent <command>` background process next to the e2e server.

Started by appstack.start_stack from the delivered tree's backend/ (PYTHONPATH=backend) for every
`pharma-agent` command a compose service of the tree runs and the baseline's compose does not
(a publish worker, say): the grading app is the e2e server alone, so such a process never ran
and the work it owns never finished (2026-12-04, design §13). It gets the e2e server's own
settings (its Postgres, Qdrant and collection alias, from E2E_POSTGRES_DSN/E2E_QDRANT_URL) and
test doubles (FakeEmbedder, ScenarioLlm), the same for every run; only the command is the
agent's. The CLI module's `load_settings`, `open_corpus_services` and `open_container`, when
present, are replaced before the command runs.
"""

import os
import sys
from functools import partial


def main(argv: list[str]) -> None:
    from pharma_agent import cli  # the delivered tree's CLI
    from tests.e2e import server as e2e  # the baseline's e2e server (copied into the tree)
    from tests.e2e.scenario_llm import ScenarioLlm
    from tests.fakes import FakeEmbedder

    settings = e2e.e2e_settings(e2e.E2EConfig.from_env(os.environ))
    cli.load_settings = lambda *a, **k: settings
    if hasattr(cli, "open_corpus_services"):
        cli.open_corpus_services = partial(cli.open_corpus_services, embedder=FakeEmbedder())
    if hasattr(cli, "open_container"):
        cli.open_container = partial(cli.open_container, llm=ScenarioLlm(), embedder=FakeEmbedder())
    sys.argv = ["pharma-agent", *argv]
    cli.app()


if __name__ == "__main__":
    main(sys.argv[1:])
