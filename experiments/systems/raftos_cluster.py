"""One attempt to start raftos, kept as evidence of why it was replaced."""

import asyncio

import raftos


async def main() -> None:
    raftos.configure({"log_path": ".", "serializer": raftos.serializers.JSONSerializer})
    await raftos.register("127.0.0.1:42371", cluster=["127.0.0.1:42372", "127.0.0.1:42373"])
    print("leader", await asyncio.wait_for(raftos.wait_until_leader("127.0.0.1:42371"), 10))


if __name__ == "__main__":
    asyncio.run(main())
