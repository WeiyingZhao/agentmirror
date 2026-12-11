from core.config import EVIDENCE


def pytest_addoption(parser):
    parser.addoption("--subject", default=None,
                     help="also check recorded runs of this subject, e.g. --subject codewall")
    parser.addoption("--db", default=str(EVIDENCE / "agentmirror.db"), help="evidence database to check")
