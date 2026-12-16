"""Run the actual IDA UI with the selected-tab trial adapter."""
import os,sys
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont
from ida.app import Window
from ida.connector_trial import ConnectorSession
def main():
    app=QApplication(sys.argv)
    if os.name=="nt":app.setFont(QFont("Segoe UI",10))
    state=Path(os.environ.get("LOCALAPPDATA",Path.home()/".local"/"share"))/"IDA-connector-trial"
    w=Window(state,session_factory=ConnectorSession,connector_trial=True);w.show()
    return app.exec()
if __name__=="__main__":raise SystemExit(main())
