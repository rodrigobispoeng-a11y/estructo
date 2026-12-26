## 28/11/2026 — U.15l (M.5) Lajes e escadas no memorial

- `lajes/memoria_memorial.py` (novo): `memoria_da_laje` escreve o resultado do processamento do pavimento, sem calcular:
  - dados (vãos, λ, h, fck, c, origem dos esforços), da memória da laje já existente;
  - maciça: uma seção por camada (positivos, negativos de borda e de continuidade), com Md, d, As,calc, As,mín
    (Tabela 19.1 e 17.3.5.2.1) e o arranjo; a origem de cada linha fica no Completo;
  - treliçada: armadura da vigota (treliça + adicional × As,nec) e cortante sem estribos (19.4.1), depois a capa;
  - nervurada: nervuras em x e em y (armadura e cortante por nervura, só a mais exigida no Intermediário, tabela no
    Completo), a capa e a armadura de mesa (tela soldada).
- `aplicacoes/memorias.py`: `memorias_de_lajes` (usa o processamento de lajes, ou refaz pela grelha das vigas);
  `memorias_do_edificio` inclui as lajes; `memoria_escada` para o documento de escada (arranjo da armação; flexão e
  cortante do lance NÃO VERIFICADO, porque a escada por arranjo não tem esforços, D-266); `nome_curto` no filtro.
- `desenho/emitir.memorial_da_selecao`: a planta de armaduras de lajes emite o memorial das lajes do pavimento; sem a
  grelha processada, avisa.
- Testes: `test_memorial_m5_lajes.py` (8; As da maciça contra a conta à mão, negativo de borda mínimo, treliçada,
  nervurada, edifício e PDF, seleção da planta, escada).
- Capturas: `/mnt/project-files/estructo/memorial/m5/`.
- Pendências (U.15m): memória da escada viga e da sapata do equilíbrio da alavanca.
