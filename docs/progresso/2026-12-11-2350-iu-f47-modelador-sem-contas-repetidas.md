## 11/12/2026 — IU.F47 modelador sem contas repetidas (MS.1)

- Pedido do Eng. Rodrigo (11/12/2026): a interface de modelagem não deve ter travamentos nem atrasos; meta de cada
  comando abaixo de 100 ms na OBRA-7, com o 3D aberto e fechado. Ordem decidida por ele: primeiro cortar as contas
  repetidas, só depois portar laços quentes (Rust). Esta é a 1ª fatia; vem junto com o #1392 (IU.F36), que mexe no
  mesmo `marcar_emendas`.
- Medido na janela real (xvfb, OBRA-7, 3D aberto, cronômetro por função): a vista 3D e a planta da tela Início,
  escondidas atrás das abas, eram refeitas a cada comando; as emendas e as tampas da laje nervurada repetida em 13
  pavimentos eram refeitas em cada um; a seção nova que o lançamento do pilar põe no catálogo remontava o 3D inteiro;
  a consistência da planta era calculada duas vezes (validação e marcadores); depois de desfazer, o próximo comando
  validava o modelo de novo.
- `encontros._marcas_de_emenda` e `_lados_da_planta`, `malha3d._tampa`: guardados pelo valor da planta (contorno e
  furos), com o mesmo cálculo do #1392 dentro.
- `Vista3D.aplicar` escondida guarda a diferença e aplica ao aparecer (`em_dia`, também antes da miniatura);
  `DesenhoPlanta.aplicar` escondida na janela marca para redesenhar ao aparecer.
- `Diferenca.sem_mudanca` (grip solto no mesmo ponto) não entra no histórico; `SubstituirSecoes.muda_vistas = False` e
  `_recarregar_3d` pula as trocas de configuração que não mudam as vistas.
- `Historico.validar_agora` (estado do projeto depois de desfazer) e `memo_consistencia` (marcadores).
- Conferido: `Cena3D` carregar, mover pilar, desfazer, mover viga, desfazer: 0 diferenças em 25,7 mil peças contra
  main + #1392; emendas iguais à regra por extenso (teste); malha igual (sha-256).
- OBRA-7 na janela (nuvem, 3D aberto), main + #1392 → este: lançar pilar 7,0 → 1,6 s; mover pilar 4,5 → 2,9 s;
  mover viga 2,5 → 1,5 s; grip 2,4 → 1,4 s; Ctrl+Y 1,8 → 1,3 s; selecionar 0,45 → 0,35 s.
- Sobra por comando: validação do modelo inteiro 0,3–0,9 s, planta redesenhada inteira 0,35–0,5 s (vigas, vazios,
  referências de captura, estilo de seleção), 3D 0,05–0,3 s, prévia do lançamento ~150 ms por movimento. Próximas
  fatias: planta incremental, validação pela diferença, 3D e prévia fora da linha da tela.
