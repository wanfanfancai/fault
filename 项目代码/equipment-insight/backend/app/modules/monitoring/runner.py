import argparse


def main():
    parser = argparse.ArgumentParser(description="运行监测独立进程")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        print("HTTP 接入和规则监测已实现。这里不连接现场订阅，避免把未实现的消费者说成正在监听。")
        return
    parser.error("现场订阅消费者未实现。测点请发到 POST /api/v1/telemetry")


if __name__ == "__main__":
    main()
