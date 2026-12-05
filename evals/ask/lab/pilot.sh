#!/bin/bash
m=$1; py=.venv/bin/python
$py run.py x2 --arm B --model $m --ids Q01,Q22
[ "$m" != oss120 ] && $py run.py x2 --arm A --model $m --ids Q01,Q22
[ "$m" != oss120 ] && $py run.py x5 --model $m --ids P01,P02,P05,P10,P26
[ "$m" != oss120 ] && $py run.py x1 --model $m --ids K001,K002,K003,K076
$py run.py x4 --model $m --source runs/x2_B_$m.jsonl
echo "PILOT DONE $m"
