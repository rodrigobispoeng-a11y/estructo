## 06/12/2026 — VP.9 wk da calculadora protendida conferido com o V-PRO

Thread «Conferir o wk da calculadora com o V-PRO». Saída do V-PRO-TQS 26.8 (0003_VPR.DAT do EST-VPRO) lida no notebook
sem gravar no TQS; rodada com 3 cordoalhas feita pelo Eng. Rodrigo. Só os números ficam nos testes.

- `tests/test_vpro_els_w_vpro.py`: V1 com 4 cordoalhas (não fissura, wk = 0; V-PRO ≤ 0,0035 mm) e com 3 (fissura de
  3,48 a 6,82 m; calculadora 0,085 mm × V-PRO 0,022 mm; tensões, P0 e passiva comparados seção a seção).
- D-1190: o V-PRO dá wk em toda seção tracionada, sem depender da passiva e sem limiar de fissuração; a calculadora
  mantém a norma (D-899), mais conservadora. Nenhuma mudança de código.
- Pendência: devolver o C1 do EST-VPRO a 4 cordoalhas (Eng. Rodrigo).
