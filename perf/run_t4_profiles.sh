# 1) audit technique des 32 types (scenario de TEST infiniteGold/instantBuild)  2) criblage APPARIE des profils de professeur sur les MEMES 18 parties que le professeur v2 de reference (benchmarks/deaths_teacher_v2.json)
export OFSI_OBS=v3
python ofsi/rl2/audit_actions.py --decisions 700 --out benchmarks/audit_actions.json
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 3 --horizon 1000 --workers 4 --seed0 41000000"
for P in defender naval diplomat economist nuclear all; do
  python ofsi/rl2/eval_big.py --agent "teacher4:{\"mods\":\"$P\"}" $A --out benchmarks/t4prof_$P.json
done
