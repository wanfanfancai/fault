"""04-01 f-string与模板输出｜通用例子。
输入：小李80分
预期：模板输出80.0分，输入字典不改变
先看README，预测后运行；main中的断言用于自行检查。
"""

def describe(student):
    return f"{student['name']}本次成绩{student['score']:.1f}分。"

def main():
    student = {'name': '小李', 'score': 80}
    before = dict(student)
    text = describe(student)
    print(text)
    assert text == '小李本次成绩80.0分。' and student == before
if __name__ == '__main__':
    main()
