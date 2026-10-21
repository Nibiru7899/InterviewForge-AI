"""Real process lifecycle with synthetic native-work stand-ins only."""

from pathlib import Path

from app.application.asr_worker import Supervisor


def idle_child(connection, model):
    marker = Path(connection.recv_bytes().decode())
    connection.send({"text": "synthetic"})
    try:
        connection.recv_bytes()
    except EOFError:
        marker.write_text("closed through pipe EOF")
    finally:
        connection.close()


def test_idle_supervisor_shutdown_is_graceful_pipe_eof(tmp_path):
    marker = tmp_path / "closed.txt"
    supervisor = Supervisor(target=idle_child)
    try:
        assert (
            supervisor.run(str(marker).encode(), "synthetic-idle", "base.en", 5, 1024)["text"]
            == "synthetic"
        )
    finally:
        supervisor.close()
    assert marker.read_text() == "closed through pipe EOF"
