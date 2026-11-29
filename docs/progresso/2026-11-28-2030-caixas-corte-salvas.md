## 28/11/2026 — Caixas de corte salvas e a caixa na folha de perspectivas

Opção recomendada «As duas» do cartão sobre as caixas de corte, adotada pela regra de não parar (D-804).

O que mudou:
- `estructo/modelo/caixas_corte.py`: `CaixaSalva` (nome, corte alinhado ou livre, `na_prancha`), validação, leitura do
  arquivo e `recorte_da_caixa` (6 números alinhada, 15 livre). `Edificio.caixas_corte`, fora da assinatura do
  processamento e do template de edifício.
- Vista 3D: painel «Caixas de corte» no trilho (nova caixa livre por 2 cliques, salvar a caixa ligada, atualizar,
  renomear, excluir; clique liga a caixa com o manipulador; a marca do item põe na prancha). Grava no projeto pelo
  comando `SubstituirCaixasCorte` (desfazer).
- Perspectivas: `perspectivas_detalhes.planta_da_caixa` e `recortar_regiao` aceitam a caixa livre (retângulo girado
  exato; inclinada pela envoltória, D-804); `regioes_das_caixas` põe as caixas marcadas como detalhes ampliados, antes
  dos automáticos e fora do máximo deles.
- Testes: `tests/test_caixas_corte_salvas.py` (oráculo à mão: losango de 4 m² na laje, pilar na quina fora).
- Capturas: `docs/capturas/VIS-painel-caixas-corte.png`, `VIS-caixa-salva-na-folha.png`.

Pendências: ok visual do Eng. Rodrigo (RV-726); D-804.
