## 26/12/2026 — AS.9u5: parede e guarda-corpo na borda dos vãos

- As macros «Abertura no piso» e «Abertura na cobertura» ganham o grupo «Na borda do vão»: em cada lado, parede, guarda-corpo ou nada (D-4043).
- A parede pesa pelo tipo e pela altura; no piso, a altura pode vir do nível de cima.
- A carga vai à barra daquele lado, ou à viga ou terça que faz o papel dela, e segue para a análise, o somatório, as verificações e as ligações.
- A prévia marca os lados carregados e as folhas trazem uma nota com o que há na borda e sobre que peças.

Testes: `tests/test_carga_na_borda_dos_vaos_as9u5.py`. Capturas: `tools/bench/capturar_as9u5.py`.

Pendências: na junção com a AS.5 (guarda-corpo como macro), o peso do guarda-corpo lançado no 3D já vai à barra; quem o lançar zera o peso na abertura ou deixa «Nada» no lado.
