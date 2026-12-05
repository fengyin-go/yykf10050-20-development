# 测试使用独立临时库，避免污染 runtime 运行数据。
import os
import tempfile

os.environ["WORKBENCH_DB"] = os.path.join(
    tempfile.mkdtemp(prefix="workbench-test-"), "test.sqlite3"
)
