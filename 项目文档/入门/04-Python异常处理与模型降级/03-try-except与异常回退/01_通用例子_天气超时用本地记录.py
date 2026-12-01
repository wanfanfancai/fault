"""04-03 try-except与异常回退｜通用例子。
输入：成功与超时两种假天气请求
预期：都调用一次；超时返回None，由调用者回退
先看README，预测后运行；main中的断言用于自行检查。
"""

class WeatherClient:

    def __init__(self, fail):
        self.fail = fail
        self.calls = 0

    def invoke(self):
        self.calls += 1
        try:
            if self.fail:
                raise TimeoutError('教学注入：天气请求超时')
            return '晴'
        except TimeoutError:
            return None

def main():
    for fail, expected in [(False, '晴'), (True, '本地记录：多云')]:
        client = WeatherClient(fail)
        response = client.invoke()
        text = response if response is not None else '本地记录：多云'
        print(text)
        assert text == expected and client.calls == 1
if __name__ == '__main__':
    main()
