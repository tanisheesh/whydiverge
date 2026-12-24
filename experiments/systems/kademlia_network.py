"""Workload: six Kademlia nodes on one asyncio loop, connected over loopback UDP.

Four keys are stored through different nodes and read back through others.
The program prints which nodes ended up holding each key.
"""

import asyncio

from kademlia.network import Server
from kademlia.utils import digest

FIRST_PORT = 42271
NODES = 6
KEYS = ["alpha", "beta", "gamma", "delta"]


async def main() -> None:
    nodes = [Server(ksize=2) for _ in range(NODES)]
    ports = {}
    for index, node in enumerate(nodes):
        await node.listen(FIRST_PORT + index, interface="127.0.0.1")
        ports[index] = node.node.id.hex()[:8]
    for node in nodes[1:]:
        await node.bootstrap([("127.0.0.1", FIRST_PORT)])
    for index, key in enumerate(KEYS):
        stored = await nodes[index].set(key, f"value-{key}")
        print("set", key, stored)
    found = await asyncio.gather(*(nodes[-1 - i].get(key) for i, key in enumerate(KEYS)))
    print("get", found)
    for key in KEYS:
        holders = [i for i, node in enumerate(nodes) if node.storage.get(digest(key)) is not None]
        print("holders", key, holders)
    print("ids", ports)
    for node in nodes:
        node.stop()


if __name__ == "__main__":
    asyncio.run(main())
