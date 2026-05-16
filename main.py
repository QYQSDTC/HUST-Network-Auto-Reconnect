"""
Author: Yiqian Qian
Description: 华科校园网自动重连，凭证从同目录的 config.json 读取
Date: 2026-05-16
FilePath: /华科校园网自动重连/main.py
"""

import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional, Tuple

import requests

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_PATH = Path(os.environ.get("HUST_NET_CONFIG", SCRIPT_DIR / "config.json"))
RECONNECT_LOG = Path(os.environ.get("HUST_NET_RECONNECT_LOG", SCRIPT_DIR / "reconnect.log"))


def setup_logger() -> logging.Logger:
    logger = logging.getLogger("hust-net")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
    )
    logger.addHandler(handler)
    return logger


log = setup_logger()


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        log.error("配置文件不存在: %s", CONFIG_PATH)
        log.error("请基于 config.example.json 复制一份 config.json 并填入本机抓包数据")
        sys.exit(1)
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def record_reconnect() -> None:
    """把重连成功的时间写入日志和 reconnect.log。"""
    now = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    log.info("重连成功 --> %s", now)
    try:
        with RECONNECT_LOG.open("a", encoding="utf-8") as f:
            f.write(f"{now}\n")
    except Exception as e:
        log.warning("写 reconnect.log 失败: %s", e)


def login(config: dict) -> Tuple[bool, Optional[int]]:
    """尝试登录。

    返回 (success, forced_sleep):
      - success=True              登录成功
      - success=False, forced=int 登录失败且需要强制等待 forced 秒
      - success=False, forced=None 登录失败，按默认退避节奏重试
    """
    url = config["url"]
    headers = config["headers"]
    data = config["data"]
    try:
        response = requests.post(url, data=data, headers=headers, timeout=10)
        content = json.loads(response.text)
        encoding = response.encoding or "utf-8"
        if content.get("result") == "fail":
            raw_msg = content.get("message", "")
            try:
                msg = raw_msg.encode(encoding).decode("utf-8")
            except Exception:
                msg = raw_msg
            log.warning("登录失败: %s", msg)
            if "认证设备响应超时" in msg:
                return False, 120
            if "正常上网时段" in msg:
                return False, 1200
            return False, None
        return True, None
    except Exception as e:
        log.error("登录请求异常: %s", e)
        return False, None


def ping(host: str, n: int = 4) -> bool:
    flag = "-n" if sys.platform.lower() == "win32" else "-c"
    cmd = ["ping", flag, str(n), host]
    try:
        result = subprocess.run(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30
        )
        return result.returncode == 0
    except Exception:
        return False


def online(hosts: list) -> bool:
    return any(ping(h) for h in hosts)


def main() -> None:
    config = load_config()
    hosts = config.get("ping_hosts", ["202.114.0.242", "8.8.8.8"])
    check_interval = int(config.get("check_interval", 60))
    retry_interval = int(config.get("retry_interval", 10))
    max_backoff = int(config.get("max_backoff", 600))

    log.info("华科校园网监控启动 (host=%s)", os.uname().nodename)
    fail_count = 0
    while True:
        if online(hosts):
            if fail_count:
                log.info("网络已恢复")
            fail_count = 0
            time.sleep(check_interval)
            continue

        log.info("网络不通，尝试登录")
        success, forced_sleep = login(config)

        if success:
            record_reconnect()
            fail_count = 0
            time.sleep(retry_interval)
            continue

        if forced_sleep is not None:
            time.sleep(forced_sleep)
            fail_count = 0
            continue

        fail_count += 1
        backoff = min(retry_interval * (2 ** (fail_count - 1)), max_backoff)
        log.info("将于 %ss 后重试 (连续失败 %s 次)", backoff, fail_count)
        time.sleep(backoff)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log.info("收到中断信号，退出")
