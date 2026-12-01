"""04-04 空响应检查与默认值｜通用例子。
输入：None、空串、空白和带空格姓名
预期：无内容用同学，有正文先去两端空白
先看README，预测后运行；main中的断言用于自行检查。
"""

def display_name(value):
    cleaned = value.strip() if isinstance(value, str) else ''
    return cleaned if cleaned else '同学'

def main():
    for value, expected in [(None, '同学'), ('', '同学'), ('   ', '同学'), (' 小李 ', '小李')]:
        result = display_name(value)
        print(repr(value), '→', result)
        assert result == expected
if __name__ == '__main__':
    main()
