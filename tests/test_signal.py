"""T.SIGNAL (WORK_PLAN 31: screenshot / screen-recording notices) — routed like REACT:
buffered for an offline recipient, never pushed, no "queued" notice to the sender."""

from node.protocol import Packet, T
from tests.test_block_and_names import _two_cells
from tests.test_node import make_node


class TestSignalRouting:
    async def test_buffered_without_push_or_offline_notice(self, tmp_path):
        n = await make_node(tmp_path, 41, genesis=True)
        await n.start()
        try:
            recipient, sender = await _two_cells(n)
            pushes = []

            class FakeApns:
                async def send(self, token, **kwargs):
                    pushes.append(token)
                    return True

                async def send_voip(self, token, **kwargs):
                    pushes.append(("voip", token))
                    return True

            n.apns = FakeApns()
            pkt = Packet(type=T.SIGNAL, payload=b"encrypted-blob",
                         from_addr=f"{sender}@{n.identity.node_id}",
                         to_addr=f"{recipient}@ghost_node_id")
            await n.router.route(pkt)

            buffered = await n.storage.get_buffered(recipient)
            assert len(buffered) == 1
            assert pushes == []
            assert await n.storage.get_buffered(sender) == []
        finally:
            await n.stop()

    async def test_blocked_sender_signal_dropped(self, tmp_path):
        n = await make_node(tmp_path, 42, genesis=True)
        await n.start()
        try:
            recipient, sender = await _two_cells(n)
            await n.storage.set_blocked(recipient, sender, True)
            await n.router.route(Packet(type=T.SIGNAL, payload=b"blob",
                                        from_addr=f"{sender}@{n.identity.node_id}",
                                        to_addr=f"{recipient}@ghost_node_id"))
            assert await n.storage.get_buffered(recipient) == []
            assert await n.storage.get_buffered(sender) == []
        finally:
            await n.stop()
