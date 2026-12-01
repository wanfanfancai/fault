"""04-02 客户端封装与返回值协议｜通用例子。
输入：10美元及配置/未配置的本地客户端
预期：得到72或70，未配置调用次数为0
先看README，预测后运行；main中的断言用于自行检查。
"""

# 课堂提示：
# 本地假结果，不联网。


class RateClient:

    def __init__(self, configured):
        self.configured = configured
        self.calls = 0

    def is_available(self):
        return self.configured

    def invoke(self):
        self.calls += 1
        return 7.2

def convert(dollars, client):
    rate = client.invoke() if client.is_available() else 7.0
    return dollars * rate

def main():
    ready = RateClient(True)
    missing = RateClient(False)
    assert convert(10, ready) == 72 and convert(10, missing) == 70
    assert ready.calls == 1 and missing.calls == 0
    print('可用72，未配置70；未配置不发起调用。')
if __name__ == '__main__':
    main()
