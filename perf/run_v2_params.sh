# Hypothese « reserve de troupes epuisee a la mort » : variantes de PARAMETRES du professeur v2 (ally_mode=threats comme la reference), memes 18 parties que benchmarks/deaths_teacher_v2.json
export OFSI_OBS=v3
A="--maps Europe,NorthAmerica,Asia --bots 20,100 --games 3 --horizon 1000 --workers 4 --seed0 41000000"
for V in "reserve05:{\"ally_mode\":\"threats\",\"reserve\":0.5}" "reserve07:{\"ally_mode\":\"threats\",\"reserve\":0.7}" "defend03:{\"ally_mode\":\"threats\",\"defend\":0.3}" "allyall:{\"ally_mode\":\"all\"}"; do
  N=${V%%:*}; J=${V#*:}
  python ofsi/rl2/eval_big.py --agent "teacher:$J" $A --out benchmarks/v2par_$N.json
done
