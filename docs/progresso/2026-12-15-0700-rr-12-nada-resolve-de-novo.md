## 15/12/2026 — RR.12: nada resolve a grelha ou o pórtico de novo depois do global sem mudança no modelo

Pedido do Eng. Rodrigo (15/12/2026 04h02 UTC): «Verifique os casos em que ainda seja pedido atualização de grelha,
esforços, etc, mesmo com processamento global feito e esforços atualizados, sem mudanças no modelador».

Roteiro novo `tools/bench/sem_refazer.py` (OBRA-3, nuvem, 4 processadores, núcleo Rust): global, consultas das janelas
(pórtico do visualizador de esforços, da planta de cargas e da estabilidade; grelha de cada pavimento), «Gerar
detalhamento» sem render, consultas, 2º global, gravar, reabrir, consultas e 3º global, contando cada
`resolver_grelha` e `portico_resolvido`.

Achados (main com o RR.10):
- Logo depois do global, nada se resolve de novo (RR.10 já cobria).
- Depois do «Gerar detalhamento», tudo se resolvia: a planta de cargas resolvia 5 grelhas e o pórtico (48,9 s), o
  visualizador de esforços o pórtico (17,7 s), o processamento do pavimento ficava bloqueado («global obrigatório»,
  PRC-03) e o 2º global refazia tudo (123 s). Causa: a etapa Protensão acrescenta os cabos em planta
  (`Pavimento.cabos_laje`, 02-SUPERIOR com 14 e 03-COBERTURA com 1), que mudavam as assinaturas do modelo; nada mais
  muda (`tools/bench/diff_modelo_gerar.py`). A grelha, o pórtico e as vigas não leem esses cabos (só a punção, D-1236 e
  colapso progressivo, e o desenho).
- O pórtico só ficava na memória da sessão: com a obra aberta de novo, as janelas o resolviam (RR.10, sobra).
- O PG.56 (#1583, 14/12) guardava o pórtico e as vigas em disco mas ficou sem `pronto`, e a chave dele nunca batia
  com a obra aberta de novo: o pickle do conteúdo grava o 2º uso de um mesmo objeto como referência, e a obra reaberta
  tem os mesmos valores em outros objetos.

O que mudou:
- PG.56 retomado sobre a main (commit dele preservado); `memoria_global.conteudo_do_modelo` pelo pickle sem a memória
  de objetos (`_pickle_sem_identidade`).
- `execucao_global`: `portico_guardado`, `portico_para_consulta` e `portico_completo` leem o pórtico do último global
  guardado em disco com o mesmo modelo e o mesmo programa (`_portico_do_ultimo_global`).
- `processamento.FORA_DA_ANALISE` = cabos em planta e `assinaturas_da_analise` (os cabos contam como lista vazia; a
  planta sem cabos tem a assinatura de antes, e o registro gravado antes continua valendo). Usadas pelas grelhas do
  global na sessão e em disco (GD.5, GD.9), pela chave do pórtico (IU.F10, PG.56), pelo plano do global (plantas
  alteradas, PRC-03), pelas memórias guardadas com o projeto (D-1040) e pelo aviso de RPU mudada depois do global
  (D-1990: o 2º Gerar não acusava mais a RPU só porque o 1º gerou os cabos). A RPU continua em todas.
- Hipótese a favor da segurança (registrada no código): a punção do pavimento fica sem os cabos novos até o pavimento
  ser processado de novo; sem eles, σcp = 0 (já o padrão, D-2240) e o colapso progressivo sem a ajuda deles.
- `tools/bench/global_assinatura.py`: ids de 12 hex normalizados e documentos de mesmo nome sem se sobrepor (o hash
  dos documentos mudava de uma rodada para outra da mesma main).

Medidas (OBRA-3, nuvem, sem perfilador):
- Depois do Gerar: esforços 17,7 → 0,14 s; planta de cargas 48,9 → 0,15 s (nenhuma grelha); grelhas do global 5 → 0
  resolvidas. 2º global 122,9 → 39,1 s. Obra reaberta: esforços 3,6 s (lê o pórtico do disco), nada resolvido; global
  37,1 s.
- Global da obra com a memória do último global: 65,4 → 25,2 s (pórtico 19,1 → 0,0; vigas 38,8 → 0,2); vigas
  `e3e9df98f147` e documentos `7a7e802443a5` iguais à rodada do zero com a memória desligada.

Testes: `tests/test_portico_reaberto_rr12.py` (4), `tests/test_cabos_fora_da_analise_rr12.py` (5, oráculo: grelha e
pórtico resolvidos com e sem os cabos gerados, texto igual), `tests/test_memoria_global_pg56.py` (18) e 194 testes
vizinhos (plano, invalidação, revisões, GD.2/GD.9/GD.10, RR.1/RR.10, IU.F10/F13, resultados salvos) passando.

Pendências: preparo das folhas com as perspectivas fora da linha da interface; RR.9 medir no notebook; RR.6 render.
