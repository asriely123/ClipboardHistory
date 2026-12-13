"""单实例保护：防止重复启动多个托盘实例，并将二次启动转为唤醒已有窗口。"""
import logging

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

logger = logging.getLogger(__name__)

DEFAULT_SERVER_NAME = "ClipboardHistory.SingleInstance"
ACTIVATE_MESSAGE = b"SHOW\n"


class SingleInstanceGuard(QObject):
    """通过本地命名管道（QLocalServer）实现单实例保护与窗口唤醒。"""

    activate_requested = Signal()

    def __init__(self, server_name: str = DEFAULT_SERVER_NAME, parent: QObject | None = None):
        super().__init__(parent)
        self._server_name = server_name
        self._server: QLocalServer | None = None

    def acquire(self, connect_timeout_ms: int = 300) -> bool:
        """尝试占用实例锁；若已有实例运行则通知其唤醒并返回 False。"""
        socket = QLocalSocket(self)
        socket.connectToServer(self._server_name)
        if socket.waitForConnected(connect_timeout_ms):
            socket.write(ACTIVATE_MESSAGE)
            socket.flush()
            socket.waitForBytesWritten(connect_timeout_ms)
            socket.disconnectFromServer()
            return False

        QLocalServer.removeServer(self._server_name)
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(self._server_name):
            logger.warning("单实例服务监听失败（%s）：%s", self._server_name, server.errorString())
            return True
        server.newConnection.connect(self._on_new_connection)
        self._server = server
        return True

    def _on_new_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            client = self._server.nextPendingConnection()
            if client is None:
                continue
            if client.bytesAvailable() > 0 or client.waitForReadyRead(200):
                data = bytes(client.readAll())
                if ACTIVATE_MESSAGE.strip() in data:
                    self.activate_requested.emit()
            client.close()
            client.deleteLater()

    def close(self) -> None:
        """停止监听并释放单实例句柄。"""
        if self._server is not None:
            self._server.close()
            self._server = None
            QLocalServer.removeServer(self._server_name)
