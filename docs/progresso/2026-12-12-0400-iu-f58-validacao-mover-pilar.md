## 12/12/2026 — IU.F58 (MS.5b): validação do mover pilar pelo valor

Frente «Modelador sem travar» (meta: todo comando < 100 ms na OBRA-7 com o 3D aberto).

## O que mudou

- `modelo/assinaturas.py`: assinatura guardada na rodada de validação e repetida pelo mesmo objeto quando não mudou
  (a comparação das memórias cai na identidade); `escalares_das_plantas`.
- `consistencia_planta`: seções dos pilares por pilar (`_por_pilar`), lajes sem apoio pelas vigas guardadas
  (`_lajes_pelas_vigas`), triagem por caixa em `vigas_soltas`.
- `planta._figuras_pilares` por pilar; vigas dos vizinhos pelo valor (também em `titulos_planta`).
- `cargas/posicao.onde_cai` em partes (`sobre_vazio`, `fora_dos_pilares`, `contornos_pelo_valor`, `no_pilar`);
  cargas pontuais e blocos validados pelo valor em `modelo/__init__`.
- `comandos.Historico`: instantâneo por `attrgetter`; retrato com as assinaturas, feito na mesma rodada da validação.
- `protensao_lajes.regiao_do_pavimento`: triagem pela caixa crua; polígonos e faixas guardados.

## Medidas (OBRA-7, gc parado como no app)

- `Historico.executar` do mover pilar (fora da tela): 213 → 114 ms (validação 143 → ~56).
- Janela (xvfb, 3D aberto), main → ramo: mover pilar 676 → 440 ms; mover viga 506 → 405; lançar pilar 629 → 473;
  grip 693 → 568; desfazer pilar lançado 428 → 285.

## Conferência

Problemas, marcadores e figuras de todas as plantas iguais à main em 7 obras × 2 sequências de 14 comandos;
`Cena3D` da OBRA-7 igual depois de mover pilar/viga e desfazer. Testes dos módulos tocados passam.

## Pendências

Redesenho da planta ~200 ms (`_figuras_vigas` ~76 ms com `acabamento_dos_encontros`, X dos vazios ~30 ms, cargas
~18 ms, desenhos ~18 ms): próxima fatia. Depois MS.6 (troca de pavimento) e MS.7 (abrir).
