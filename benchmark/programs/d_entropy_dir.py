"""A random id and a directory listing."""
import os
import uuid

os.makedirs("queue", exist_ok=True)
for number in range(5):
    open(f"queue/{number}.msg", "w").close()
owner = uuid.uuid4().hex  # CAUSE: entropy
for name in os.listdir("queue"):  # CAUSE: dirorder
    print(owner[:6], name)
