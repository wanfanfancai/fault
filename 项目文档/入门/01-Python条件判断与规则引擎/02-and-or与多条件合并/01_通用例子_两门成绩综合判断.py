"""01-02 and-or与多条件合并｜通用例子。
输入：两门成绩(80,90)、(50,90)、(35,50)
预期：通过、需要补考、重点辅导
先看README，预测后运行；main中的断言用于自行检查。
"""

def result(chinese, math):
    if chinese < 40 or math < 40:
        return '重点辅导'
    if chinese < 60 or math < 60:
        return '需要补考'
    return '通过'

def main():
    for values, expected in [((80, 90), '通过'), ((50, 90), '需要补考'), ((35, 50), '重点辅导')]:
        actual = result(*values)
        print(values, '→', actual)
        assert actual == expected
if __name__ == '__main__':
    main()
