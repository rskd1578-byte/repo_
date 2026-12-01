"""Team keyword library.

One importable Robot library (``Library    qa_lib.QaLibrary``) assembled with PythonLibCore's
DynamicCore from small, single-purpose component classes. Add a component, register it in
``QaLibrary.__init__`` and its @keyword methods appear in the same library namespace.
"""

from robotlibcore import DynamicCore

from qa_lib.keywords.email import EmailKeywords
from qa_lib.keywords.files import FileKeywords
from qa_lib.keywords.inputs import InputFileKeywords
from qa_lib.keywords.messaging import MessagingKeywords
from qa_lib.keywords.testdata import TestDataKeywords

__version__ = "0.1.0"


class QaLibrary(DynamicCore):  # type: ignore[misc]  # robotlibcore ships no type hints
    """Project-specific keywords: test data, input files (XML/Excel), email, file validation, messaging.

    Generic HTTP, browser and SQL keywords come from RequestsLibrary, Browser and
    DatabaseLibrary. This library only holds what those don't do for us.
    """

    ROBOT_LIBRARY_SCOPE = "GLOBAL"
    ROBOT_LIBRARY_VERSION = __version__

    def __init__(self) -> None:
        # Plain constructor injection: components that need each other get the shared instance.
        testdata, files = TestDataKeywords(), FileKeywords()
        self.messaging = MessagingKeywords()
        super().__init__([testdata, files, InputFileKeywords(testdata, files), EmailKeywords(), self.messaging])
