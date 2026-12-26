## 22/12/2026 — VI.11b2a Protendidas no TQS: RPUs e V-PRO por script, viga protendida pelo pórtico

- **RPUs no TQS sem controlar a tela:** `tools/tqs_ponte/editor_protendidas.py` lança as RPUs do `ida.json` no editor de
  lajes protendidas, detalha, gera os cabos e calcula o hiperestático; a ponte marca o pavimento protendido e as vigas
  protendidas antes do processamento. Só em edifícios de teste.
- **V-PRO por script:** `tools/tqs_ponte/vpro_no_tqs.py` lança os cabos e lê os resultados (forças, tensões, passiva,
  cortante). O V-PRO exige o modelo estrutural VI: `obra_padrao_prot_tqs --modelo-vi`.
- **D-2530:** a viga protendida usa o pórtico espacial no ELU, como o TQS. Md da V6 no meio: 2 575 → 2 412 kN·m (V-PRO
  2 415); passiva máxima 11,0 → 6,5 cm².
- **D-2531:** o comparador lia o momento da passiva da protendida; agora lê o da viga.
- **D-2532 (aberta):** perdas e MRd do V-PRO, 1 a 7 % menos conservadores que os nossos.
- **Global no Windows:** o arquivo temporário do pórtico preso por outro programa (antivírus) derrubava o pórtico; o
  global insiste por até 15 s.
- **1º placar com RPUs (5 tipos, antes da D-2530):** 1 212 grandezas dentro e 77 fora; reações 100 % na meta de 5 %, aço
  96 % na de 10 %, soma das reações a 1 %.
- **Pendências:** placar no modelo VI e com a D-2530; V1 do Tipo (reações +3 %); momentos menores dos pilares internos;
  D-2403; versão de 19 tipos.
