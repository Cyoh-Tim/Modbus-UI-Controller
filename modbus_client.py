import sys
from PyQt5.QtWidgets import *
from PyQt5.QtCore import QTimer, Qt, QObject, QEvent
from pymodbus.client import ModbusTcpClient

class HoverToolTip(QObject):
    def __init__(self, widget, text):
        super().__init__(widget)
        self.widget = widget
        self.text = text
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if obj == self.widget and event.type() == QEvent.Enter:
            QToolTip.showText(self.widget.mapToGlobal(self.widget.rect().bottomRight()), self.text)
        elif obj == self.widget and event.type() == QEvent.Leave:
            QToolTip.hideText()
        return False

class ModbusApp(QWidget):
    def __init__(self):
        super().__init__()
        self.client = None
        self.timer = QTimer()
        self.timer.timeout.connect(self.read_data)
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("PLC Modbus Monitor")

        self.ip = QLineEdit("192.168.0.10")
        self.port = QLineEdit("502")
        self.slave = QLineEdit("1")
        self.addr_input = QLineEdit("D0")
        self.count = QLineEdit("5")
        self.write_val = QLineEdit("100")

        self.btn_connect = QPushButton("Connect")
        self.btn_read = QPushButton("Read")
        self.btn_write = QPushButton("Write D")
        self.btn_coil_on = QPushButton("M ON")
        self.btn_coil_off = QPushButton("M OFF")
        self.btn_auto = QPushButton("Auto Start")

        for b in [self.btn_read, self.btn_write, self.btn_coil_on, self.btn_coil_off, self.btn_auto]:
            b.setEnabled(False)

        self.log = QTextEdit()
        self.log.setReadOnly(True)

        layout = QVBoxLayout()
        layout.addLayout(self.row_with_help("IP", self.ip, "PLC IP 주소를 입력하세요"))
        layout.addLayout(self.row_with_help("Port", self.port, "Modbus TCP 포트 번호"))
        layout.addLayout(self.row_with_help("Slave", self.slave, "PLC 슬레이브 ID"))
        layout.addLayout(self.row_with_help("Address (D/M)", self.addr_input, "D: 레지스터, M: 코일"))
        layout.addLayout(self.row_with_help("Count", self.count, "읽거나 쓸 개수"))
        layout.addLayout(self.row_with_help("Write Value", self.write_val, "D 영역에 쓸 값 (숫자)"))

        for b in [self.btn_connect, self.btn_read, self.btn_write, self.btn_coil_on, self.btn_coil_off, self.btn_auto]:
            layout.addWidget(b)
        layout.addWidget(self.log)

        self.setLayout(layout)

        self.btn_connect.clicked.connect(self.connect_plc)
        self.btn_read.clicked.connect(self.read_data)
        self.btn_write.clicked.connect(self.write_register)
        self.btn_coil_on.clicked.connect(lambda: self.write_coil(True))
        self.btn_coil_off.clicked.connect(lambda: self.write_coil(False))
        self.btn_auto.clicked.connect(self.toggle_auto)

    def row_with_help(self, label, widget, tooltip):
        h = QHBoxLayout()
        h.addWidget(QLabel(label))
        h.addWidget(widget)
        help_icon = QLabel("?")
        help_icon.setStyleSheet("color: blue; font-weight: bold;")
        HoverToolTip(help_icon, tooltip)
        h.addWidget(help_icon)
        return h

    def log_msg(self, msg):
        self.log.append(msg)

    def is_connected(self):
        if not self.client:
            QMessageBox.warning(self, "경고", "먼저 PLC에 연결하세요!")
            return False
        if not self.client.connected:
            QMessageBox.warning(self, "경고", "PLC 연결 상태가 아닙니다!")
            return False
        return True

    def parse_address(self):
        text = self.addr_input.text().upper()
        if text.startswith("D"):
            return "D", int(text[1:])
        elif text.startswith("M"):
            return "M", int(text[1:])
        else:
            raise Exception("주소는 D0 또는 M0 형식으로 입력")

    def connect_plc(self):
        try:
            self.client = ModbusTcpClient(self.ip.text(), port=int(self.port.text()))
            if self.client.connect():
                QMessageBox.information(self, "성공", "PLC 연결 성공")
                for b in [self.btn_read, self.btn_write, self.btn_coil_on, self.btn_coil_off, self.btn_auto]:
                    b.setEnabled(True)
                self.log_msg("PLC 연결됨")
            else:
                QMessageBox.critical(self, "실패", "PLC 연결 실패")
        except Exception as e:
            QMessageBox.critical(self, "에러", str(e))

    def read_data(self):
        if not self.is_connected(): return
        try:
            area, addr = self.parse_address()
            slave = int(self.slave.text())
            count = int(self.count.text())
            if area == "D":
                rr = self.client.read_holding_registers(addr, count, slave=slave)
                if not rr.isError():
                    self.log_msg(f"D{addr}: {rr.registers}")
                else:
                    self.log_msg("Read 실패")
            elif area == "M":
                rr = self.client.read_coils(addr, count, slave=slave)
                if not rr.isError():
                    self.log_msg(f"M{addr}: {rr.bits}")
                else:
                    self.log_msg("Read 실패")
        except Exception as e:
            QMessageBox.critical(self, "에러", str(e))

    def write_register(self):
        if not self.is_connected(): return
        try:
            area, addr = self.parse_address()
            slave = int(self.slave.text())
            val = int(self.write_val.text())
            if area != "D":
                QMessageBox.warning(self, "경고", "D 영역만 쓰기 가능")
                return
            rq = self.client.write_register(addr, val, slave=slave)
            if rq.isError():
                self.log_msg("Write 실패")
            else:
                self.log_msg(f"D{addr} = {val}")
        except Exception as e:
            QMessageBox.critical(self, "에러", str(e))

    def write_coil(self, state):
        if not self.is_connected(): return
        try:
            area, addr = self.parse_address()
            slave = int(self.slave.text())
            if area != "M":
                QMessageBox.warning(self, "경고", "M 영역만 가능")
                return
            rq = self.client.write_coil(addr, state, slave=slave)
            if rq.isError():
                self.log_msg("Coil 실패")
            else:
                self.log_msg(f"M{addr} {'ON' if state else 'OFF'}")
        except Exception as e:
            QMessageBox.critical(self, "에러", str(e))

    def toggle_auto(self):
        if not self.is_connected(): return
        if self.timer.isActive():
            self.timer.stop()
            self.btn_auto.setText("Auto Start")
            self.log_msg("자동 중지")
        else:
            self.timer.start(1000)
            self.btn_auto.setText("Auto Stop")
            self.log_msg("자동 시작")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = ModbusApp()
    win.resize(450, 550)
    win.show()
    sys.exit(app.exec_())
