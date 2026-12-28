import asyncio

from best_sandbox import Command, Sandbox, local_backend
from best_vfs import MemoryVolume
from pydantic import BaseModel, RootModel

Text = RootModel[str]


class NoArgs(BaseModel, extra="forbid"):
    pass


async def main():
    source = MemoryVolume(
        {
            "numbers.txt": "20 22",
            "sum.py": """import os
with open(os.environ["INPUT_FILE"]) as data:
    print(sum(map(int, data.read().split())))
""",
        }
    )
    box = Sandbox.create(
        backend=local_backend(volume_mode="sync"),
        env={"INPUT_FILE": "input/numbers.txt", "LABEL": "default"},
        mounts={"/input": source},
        commands=[
            Command(
                "job_label",
                input=NoArgs,
                output=Text,
                handler=lambda scope, _: Text(scope.env["LABEL"] + "\n"),
            )
        ],
    )
    try:
        async with box.spawn(env={"LABEL": "session"}) as s:
            run = await s.bash(
                'set -e\nprintf "%s\\n" "$LABEL"\npython3 input/sum.py\njob_label',
                env={"LABEL": "once"},
            )
            if run.exit_code:
                raise RuntimeError(run.stderr)
            after = await s.python('import os; print(os.environ["LABEL"])')
            if after.exit_code:
                raise RuntimeError(after.stderr)
            print(run.stdout + after.stdout, end="")
    finally:
        await box.close()


asyncio.run(main())
