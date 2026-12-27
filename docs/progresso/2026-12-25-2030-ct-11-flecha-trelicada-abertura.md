## 25/12/2026 — CT.11: a flecha da laje treliçada com abertura usa o aço detalhado

- **Defeito:** com vigota cortada por abertura, ou na laje recortada, o pavimento inteiro ia para a flecha com a taxa mínima de armadura.
- **Correção:** `lajes/armadura_grelha.py` lê o trecho de cada pedaço de vigota, do eixo da viga até a ponta na abertura (D-3313).
- **Efeito:** flecha de 2 % a 5 % menor no modelo de seis lajes com aberturas; as nove obras-padrão da nuvem não mudam.
- **Revisão:** aprovada na 1ª rodada.
- **Testes:** `tests/test_flecha_trelicada_com_abertura_d3313.py`, com as vigotas nas duas direções e o aço contado à mão.
- **Dúvidas:** D-3313; próxima D-3314.
- **Pendências:** nenhuma.
