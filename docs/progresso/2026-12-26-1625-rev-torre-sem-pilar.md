## 26/12/2026 — REV: pranchas da metálica com uma torre sem pilar

`metalica_elevacoes.torres` parava com erro («min() iterable argument is empty») quando a obra tinha duas torres e as vigas de uma delas não se
prendiam a pilar por parafuso. A torre sem pilar agora só fica de fora da procura do pilar mais perto. As outras pranchas não mudam.

Teste: `test_torres_metalicas_sem_pilar.py`.
