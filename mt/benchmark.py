#!/usr/bin/env python3
"""Measure the real native translator on this device, with editable reference examples."""
import json
import statistics
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import native_mt

CASES = [
 ("오늘 평양의 낮최고기온은 5도입니다.", "今日の平壌の最高気温は5度です。"),
 ("조선로동당 중앙위원회가 회의를 진행하였습니다.", "朝鮮労働党中央委員会が会議を行いました。"),
 ("김정은동지께서 새로 일떠선 공장을 돌아보시였습니다.", "金正恩同志が新たに建設された工場を視察されました。"),
 ("농장원들은 올해 알곡생산계획을 넘쳐 수행하였습니다.", "農場員たちは今年の穀物生産計画を超過達成しました。"),
 ("다음은 어린이들을 위한 만화영화입니다.", "次は子供たちのためのアニメ映画です。"),
 ("경기는 오후 세시부터 시작됩니다.", "試合は午後3時から始まります。"),
 ("아니, 나는 아직 집에 돌아가지 않았어.", "いや、私はまだ家に帰っていないよ。"),
 ("래일은 북부지방에서 눈이 내리겠습니다.", "明日は北部地方で雪が降るでしょう。"),
]
def main():
    print("Warmup (excluded from timings)",file=sys.stderr)
    native_mt.translate("안녕하십니까.","ko")
    times=[]
    for source,reference in CASES:
        result=native_mt.translate(source,"ko")
        times.append(result["ms"])
        print(json.dumps({"source":source,"reference":reference,**result},ensure_ascii=False),flush=True)
    print(json.dumps({"count":len(times),"median_ms":statistics.median(times),
                      "max_ms":max(times),"under_3000_ms":sum(x<=3000 for x in times),
                      "note":"Reference translations for manual review; no automatic accuracy score."},ensure_ascii=False))
if __name__=="__main__":
    main()
