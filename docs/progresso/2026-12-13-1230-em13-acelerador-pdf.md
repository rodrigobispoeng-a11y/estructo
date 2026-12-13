## 13/12/2026 — EM.13 PDF com o acelerador em C do reportlab

Pedido do Eng. Rodrigo (13/12, «Pode seguir com o acelerador»), depois do EM.12: o PDF da folha passava ~2,2 milhões
de números pelo `fp_str` do reportlab em Python puro.

O que mudou:
- `rl_accel==0.9.0` no `requirements.txt` (BSD, ReportLab Inc.; wheel abi3 para win_amd64, sem dependências), linha
  em `docs/inventario/LICENCAS.md` e `_rl_accel` nos `hiddenimports` do instalador (o reportlab o importa por nome
  dentro de um try, o PyInstaller não o acharia). Nenhuma linha do Estructo muda: o reportlab usa o acelerador sozinho.

Resultado (OBRA-3, nuvem, xvfb, 36 folhas em DXF e PDF, preparo das folhas desligado, duas rodadas de cada):
43,0/45,0 s → 41,2/41,3 s. Os 30 PDF iguais (fora a data e o ID) aos de sem o acelerador.

O resto do PDF é o desenho das entidades pelo ezdxf para o canvas (`desenhar_no_canvas`, 12,8 s nas 36 folhas) e a
montagem da folha (`dxf_da_folha`, 12,6 s, comum ao DXF).

Testes: `tests/test_pdf_acelerador_em13.py` (o reportlab usa o acelerador; `fp_str` e base 85 iguais aos do Python
puro do próprio reportlab, rodado num processo sem o acelerador).
