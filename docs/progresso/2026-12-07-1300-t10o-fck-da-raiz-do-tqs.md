## 07/12/2026 — T.10o fck do edifício do TQS sem a API

- Item: T.10o (achado da 9ª rodada VI.10: OBRA-3 com estribo mínimo de C30 no Estructo e de C40 no TQS). D-1215.
- Causa: a importação sem volta.json ficava com o fck passado na chamada, e a validação por obra real o tirava do RELGER
  da 1ª planta, que guarda o fck do último processamento daquela planta (OBRA-3: C30; edifício regravado em C40 depois).
- O que mudou:
  - `estructo/tqs/criterios_pasta.py` (novo): `ler_fck` (CRITESC/GRELHANL/CRESCRIT da raiz para vigas e lajes; SELEC
    para pilares; DIMSAP/PRESAP/BLOCO para fundações) e `listagens_desatualizadas` (RELGER com fck diferente).
  - `estructo/tqs/edificio_pasta.py`: `EdificioPasta.fck` lido em `ler_pasta`; `importar` aplica pilares e fundações e
    avisa quando o fck de vigas escolhido difere do TQS; o volta.json continua valendo por cima.
  - `estructo_ui/janelas/importar_tqs.py`: o campo passa a «fck de vigas e lajes» e vem preenchido com o do TQS.
  - `tools/validar_obra.py`: fck da raiz (RELGER só na falta); «fck adotado» diz a origem de cada um; aviso de listagem
    desatualizada.
- Conferência: notebook, 3 obras (ver a entrada da thread; OBRA-3 C40/C30/C30, OBRA-1 e OBRA-2 C30).
- Pendências: na OBRA-3 só o 02-SUPERIOR foi reprocessado em C40 no TQS; as outras plantas do TQS estão em C30 e a
  comparação de aço delas não é com o mesmo concreto (o relatório avisa).
