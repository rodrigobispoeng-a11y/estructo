## 10/12/2026 — VI.2a lajes dentro do pórtico (ADR-0016)

- `estructo/analitico/modelo_vi.py`: `incorporar_lajes(projeto, edificio, snap)` põe no pórtico as barras de laje das
  grelhas de todas as plantas (Modelo VI do TQS), divide as vigas nos nós da laje (offset rígido ao eixo), troca os
  apoios da grelha por ligações do pórtico e liga a base do pilar que nasce em laje aos nós da seção (D-1411).
- Ainda NÃO ligado ao `portico.gerar` nem às cargas (VI.2b/VI.3): nada muda no processamento nem nas pranchas.
- Teste `tests/test_modelo_vi_montagem.py`: equilíbrio, cinemática do elo rígido, divisão da viga sem mudar o pórtico.
- OBRA-10: 299 → 4.821 nós, 429 → 6.261 barras (4.766 de laje); monta e resolve (Σ reações = cargas); 3 avisos
  VI-NASCE-LAJE (P305–P307 sem nó de laje na seção). Incorporar custa ~50 s (gera as grelhas de novo).
- Próximo: VI.2b ligar ao processamento quando `modelo_estrutural = "VI"` junto com a VI.3 (cargas na laje).
