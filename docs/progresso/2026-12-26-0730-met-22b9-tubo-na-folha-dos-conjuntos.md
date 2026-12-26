## 26/12/2026 — MET.22b9: o tubo na folha dos conjuntos

- **Corte:** o tubo aparece com a parede, e não hachurado como barra maciça; a chapa que o atravessa se vê por dentro. Vale para tubo redondo e retangular, pelos critérios ou do IFC.
- **Rasgos:** a folha do conjunto e a da peça simples dizem as medidas dos rasgos das pontas e do rasgo passante do X, com a posição dele em cada lado do tubo, que a chapa inclinada desloca. Antes só apareciam no detalhe do nó.
- **Testes:** `tests/test_tubo_na_folha_dos_conjuntos_met22b9.py`, com a área da parede e o rasgo conferidos à mão.
- **Captura:** `docs/capturas/met22b9-1-tubos.png`, por `tools/bench/capturar_met22b.py <pasta> tubo`.

**Pendências:** os rasgos não estão no 3D, no IFC nem no arquivo de corte (CNC), que mostram o tubo inteiro. Na peça curta, a letra do corte ainda encosta no texto do comprimento (já era assim).
