## 01/01/2027 — CI: o teste de tração da emenda por chapa (MET.14l2b) roda serial

- Três lotes seguidos tiveram problema na parte 1 do CI no Linux: cortada nos 55 min (14h36), 48 min (15h37, antes
  eram 25) e «runner has received a shutdown signal» (21h11). Nenhum teste reprovado.
- Medida na parte 1 (metade 1/16, -n 3, VmRSS/ru_maxrss por teste): `test_na_tracao_a_chapa_se_solta_e_a_forca_vai_as_talas_e_cantoneiras`
  subiu um processo de 3,1 para 5,4 GB (o maior salto da parte, +2,3 GB); sozinho leva 3,4 GB e 46 s. Com -n 4 em
  16 GB, a parte 1 esgota a memória (reproduzido aqui: o kernel matou processos com -n 4).
- O teste entra em `TESTES_SERIAIS` (tests/conftest.py), como os seis do MET.14l em 29/12: roda no passo dos seriais,
  num processo próprio. Nenhum teste deixa de rodar; oráculo e tolerância intactos.
