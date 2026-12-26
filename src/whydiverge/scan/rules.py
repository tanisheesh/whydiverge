"""What counts as a source, keyed by fully resolved name."""

import sys
from dataclasses import dataclass

CATEGORIES = (
    "clock",
    "rng",
    "entropy",
    "hashseed",
    "dirorder",
    "threads",
    "identity",
    "network",
)


@dataclass(frozen=True)
class Rule:
    """Why a call to this name can make two runs differ."""

    category: str
    reason: str
    confidence: str = "high"
    source_up_to_args: int | None = None
    """If set, the call is a source only with at most this many arguments."""
    controlled: bool = True
    """Is there a control that can reach it?"""


def _table(names: str, rule: Rule) -> dict[str, Rule]:
    return dict.fromkeys(names.split(), rule)


_READS_CLOCK = Rule("clock", "reads the current time")
_THREAD = Rule("threads", "starts a thread, whose timing is up to the operating system")
_TASK = Rule("threads", "task order depends on timers and I/O readiness", "low")
_PROCESS = Rule("threads", "starts a process, which no control can schedule", controlled=False)
_NETWORK = Rule(
    "network", "arrival order and timing come from the kernel", "medium", controlled=False
)
_POLL = Rule(
    "network", "which sockets are ready depends on kernel timing", "medium", controlled=False
)
_FOREIGN = Rule(
    "native", "calls C code, which may read any source unseen", "medium", controlled=False
)
_WHO_AM_I = Rule("identity", "the operating system chooses this number", controlled=False)

RULES: dict[str, Rule] = {
    **_table(
        "time.time time.time_ns time.monotonic time.monotonic_ns time.perf_counter "
        "time.perf_counter_ns time.process_time time.process_time_ns time.thread_time "
        "time.thread_time_ns time.clock_gettime time.clock_gettime_ns datetime.datetime.now "
        "datetime.datetime.utcnow datetime.datetime.today datetime.date.today",
        _READS_CLOCK,
    ),
    **_table(
        "time.localtime time.gmtime time.ctime time.asctime",
        Rule(
            "clock", "reads the current time when called without an argument", source_up_to_args=0
        ),
    ),
    **_table("ctypes.CDLL ctypes.WinDLL ctypes.PyDLL ctypes.cdll.LoadLibrary", _FOREIGN),
    "time.strftime": Rule(
        "clock", "formats the current time when no time is given", source_up_to_args=1
    ),
    **_table(
        "asyncio.wait_for asyncio.timeout",
        Rule("clock", "a timeout decides what happens", "low"),
    ),
    **_table(
        "random.random random.uniform random.randint random.randrange random.choice random.choices "
        "random.sample random.shuffle random.gauss random.normalvariate random.getrandbits "
        "random.betavariate random.expovariate random.gammavariate random.lognormvariate "
        "random.paretovariate random.triangular random.vonmisesvariate random.weibullvariate "
        "random.randbytes random.binomialvariate",
        Rule("rng", "uses the shared generator, which starts from system entropy unless seeded"),
    ),
    **_table(
        "random.Random random.seed numpy.random.default_rng numpy.random.RandomState "
        "numpy.random.seed numpy.random.SeedSequence numpy.random.PCG64 numpy.random.PCG64DXSM "
        "numpy.random.MT19937 numpy.random.Philox numpy.random.SFC64",
        Rule("rng", "seeds itself from system entropy without an argument", source_up_to_args=0),
    ),
    **_table(
        "numpy.random.rand numpy.random.randn numpy.random.randint numpy.random.random "
        "numpy.random.random_sample numpy.random.sample numpy.random.ranf numpy.random.bytes "
        "numpy.random.choice numpy.random.shuffle numpy.random.permutation numpy.random.normal "
        "numpy.random.standard_normal numpy.random.uniform numpy.random.beta "
        "numpy.random.binomial numpy.random.exponential numpy.random.gamma "
        "numpy.random.multivariate_normal numpy.random.poisson",
        Rule(
            "rng", "uses NumPy's shared generator, which starts from system entropy unless seeded"
        ),
    ),
    **_table(
        "os.urandom os.getrandom uuid.uuid1 uuid.uuid4 uuid.uuid6 uuid.uuid7 random.SystemRandom "
        "secrets.token_bytes secrets.token_hex secrets.token_urlsafe secrets.choice "
        "secrets.randbelow secrets.randbits secrets.SystemRandom",
        Rule("entropy", "reads operating system entropy, which cannot be seeded"),
    ),
    **_table(
        "os.listdir os.scandir os.walk os.fwalk glob.glob glob.iglob",
        Rule("dirorder", "the order of directory entries is arbitrary"),
    ),
    **_table(
        "threading.Thread threading.Timer _thread.start_new_thread "
        "concurrent.futures.ThreadPoolExecutor concurrent.futures.thread.ThreadPoolExecutor "
        "asyncio.to_thread multiprocessing.pool.ThreadPool multiprocessing.dummy.Pool",
        _THREAD,
    ),
    **_table(
        "multiprocessing.Process multiprocessing.Pool concurrent.futures.ProcessPoolExecutor "
        "subprocess.Popen os.fork",
        _PROCESS,
    ),
    **_table(
        "asyncio.create_task asyncio.ensure_future asyncio.gather asyncio.TaskGroup "
        "asyncio.as_completed concurrent.futures.as_completed",
        _TASK,
    ),
    **_table(
        "asyncio.wait concurrent.futures.wait",
        Rule("identity", "returns sets of objects, which iterate in memory address order", "low"),
    ),
    **_table(
        "socket.socket socket.create_connection socket.create_server socket.socketpair "
        "asyncio.open_connection asyncio.start_server urllib.request.urlopen",
        _NETWORK,
    ),
    **_table(
        "select.select select.poll select.epoll select.kqueue selectors.DefaultSelector "
        "selectors.SelectSelector selectors.PollSelector selectors.EpollSelector",
        _POLL,
    ),
    "id": Rule("identity", "returns a memory address"),
    "hash": Rule("hashseed", "str and bytes hashes change with PYTHONHASHSEED"),
    **_table("os.getpid os.getppid threading.get_ident threading.get_native_id", _WHO_AM_I),
}

# Methods whose receiver type is unknown, but whose name is telling enough.
METHOD_RULES: dict[str, Rule] = {
    "iterdir": Rule("dirorder", "the order of directory entries is arbitrary"),
    "rglob": Rule("dirorder", "the order of directory entries is arbitrary"),
    "run_in_executor": _THREAD,
}
# Too common as plain method names, so these need a hint about the receiver.
PATH_METHODS = {"glob": Rule("dirorder", "the order of directory entries is arbitrary", "medium")}

SET_ORDER = Rule("hashseed", "iterates a set, whose order depends on hashes")
SET_OF_OBJECTS = Rule(
    "identity",
    "iterates a set that may hold objects, which hash by address unless they define __hash__",
    "medium",
    # Only Linux lets an ordinary process switch address randomisation off.
    controlled=sys.platform == "linux",
)
SET_POP = Rule("hashseed", "set.pop() removes an arbitrary element")
SET_TEXT = Rule("hashseed", "shows a set, whose order depends on hashes")

# Wrapping a source in one of these hides the order of its items.
ORDER_FREE = frozenset({"sorted", "len", "set", "frozenset", "min", "max", "sum", "any", "all"})
