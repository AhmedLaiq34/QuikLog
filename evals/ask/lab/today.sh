#!/bin/bash
py=.venv/bin/python
case $1 in
oss20)
  $py run.py x5 --model oss20
  $py run.py x2 --arm B --model oss20 --ids Q09,Q13,Q18,Q24,Q26,Q30
  $py run.py x2 --arm A --model oss20 --ids Q09,Q13,Q18,Q24,Q26,Q30
  $py run.py x4 --model oss20 --source runs/x2_A_oss20.jsonl ;;
qwen)
  $py run.py x5 --model qwen
  $py run.py x1 --model qwen
  $py run.py x4 --model qwen --source runs/x2_B_oss20.jsonl
  $py run.py x2 --arm A --model qwen --ids Q13,Q24,Q26 ;;
oss120)
  $py run.py x2 --arm B --model oss120 --set X3 ;;
esac
echo "TODAY DONE $1"
