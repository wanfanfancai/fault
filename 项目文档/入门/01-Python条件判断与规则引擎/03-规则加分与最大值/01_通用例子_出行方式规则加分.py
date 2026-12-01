"""01-03 规则加分与最大值｜通用例子。
输入：下雨且路远；不下雨且路近；所有选项0分
预期：推荐打车、步行、无推荐
先看README，预测后运行；main中的断言用于自行检查。
"""

def recommend(raining, far):
    scores = {'步行': 0, '公交': 0, '打车': 0}
    if not raining:
        scores['步行'] += 2
    if far:
        scores['公交'] += 2
    if raining:
        scores['公交'] += 1
        scores['打车'] += 3
    if far and raining:
        scores['打车'] += 1
    return (scores, max(scores, key=scores.get))

def main():
    scores, choice = recommend(True, True)
    print(scores, '→', choice)
    assert choice == '打车' and scores['打车'] == 4
    assert recommend(False, False)[1] == '步行'
    empty = {'A': 0, 'B': 0}
    choice = max(empty, key=empty.get) if sum(empty.values()) > 0 else '无推荐'
    assert choice == '无推荐'
if __name__ == '__main__':
    main()
