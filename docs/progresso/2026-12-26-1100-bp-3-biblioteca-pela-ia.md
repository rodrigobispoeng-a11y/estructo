## 26/12/2026 — BP.3: a biblioteca do escritório pelos comandos da IA

- Consulta: `listar_biblioteca` e `ler_item_da_biblioteca`, com perfis, aços, meios de ligação, telhas e painéis, a origem e se o projeto usa o item.
- Mudança: `criar_na_biblioteca`, `copiar_na_biblioteca`, `editar_na_biblioteca`, `apagar_da_biblioteca` e `usar_perfis_da_biblioteca`. Sempre vira
  proposta, e só o aceite no painel «Propostas da IA» grava (D-3760).
- As conferências são as da Central, que passou a usar as mesmas funções (`biblioteca.mudar`, `com_uso`, `meios_proprios.que_valem`).
- Oráculo: cada item de fábrica copiado sai dos dados igual ao que entrou.
- Revisão independente: reprovou por três pontos, corrigidos. A cópia de um perfil com medida nova guardava a área e a massa da seção antiga; o
  engenheiro aceitava sem ver os valores, que agora aparecem no painel com as unidades e os avisos; e faltava o nível novo num teste do catálogo.
- Captura: `docs/capturas/bp-3-propostas-da-biblioteca.png`, por `tools/bench/capturar_bp3.py`.
