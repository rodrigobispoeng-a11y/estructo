## 27/12/2026 — MET.29v: a viga que chega ao topo do pilar

- Na cobertura, a chapa de topo sugerida não passa mais do pilar, e a conta usa o pilar até onde ele acaba (D-4423, resolve a D-3265). Antes a fila de cima ficava sem a mesa do pilar atrás.
- O fim do pilar vem do modelo. Na calculadora avulsa há o campo «Topo do pilar acima da viga».
- Parafuso ou solda sem pilar atrás é recusado, com quanto falta subir o pilar.
- As ligações da cobertura ficam num grupo próprio na lista. As já calculadas que tinham o pilar como contínuo ficam desatualizadas: releia os esforços e peça «Sugerir medidas».
- Exemplo (W 310 × 38,7 em HP 250 × 62,0, 40 kN·m e 60 kN): o parafuso mais solicitado passa de 30 %, com a chapa estendida e o pilar que segue, a 64 %.
- Viga em tubo rente ao topo: os furos vão para os lados do tubo, entre os enrijecedores do pilar. Quando não cabem, o cálculo recusa e diz quanto falta subir o pilar.
- Testes em `test_topo_do_pilar_met29v.py`. Nos testes antigos, as ligações que cobriam mezanino e cobertura com um detalhe só dizem agora onde o pilar acaba.
- Pendências: nó de treliça no apoio e na cumeeira; tubo com chapa parafusada ou achatado, que espera o 3D do #2801.
