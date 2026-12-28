## 28/12/2026 — MET.28p: viga em tubo, viga U e viga inclinada comparadas com o CYPE Connect

- Três casos modelados à mão no CYPE Connect v2026.a, sem gravar nada, com chapa de topo de 10 mm na alma de uma IPE 400 e S275: tubo 200 × 100 × 8, UPN 200 e IPE 300 subindo 10°.
- **Inclinada e tubo:** corte e pressão de contato nos parafusos a menos de 1 % do CYPE. Solda da alma da inclinada a 0,6 %. A solda do tubo dá 14 % menos porque o CYPE não solda os cantos redondos.
- **U:** corte até 8 % de diferença. A tração e a solda dão mais aqui (39 contra 19 % no parafuso mais puxado) e dependem do trecho de viga modelado e da ponta dele, porque a viga torce. Aberta na D-4374.
- Nenhuma mudança no cálculo. Três testes novos em `tests/test_ligacao_casos_cype.py`. Quadro e leitura das diferenças na D-4370 e na D-4373.
- Revisor: reprovou os registros na 1ª rodada (módulo do aço não dito, «a favor da segurança» no U sem base, ressalvas do tubo omitidas); aprovou na 2ª, com dois acertos de texto feitos.
- Pendências: a torção do U (D-4374, MET.28q); as tolerâncias foram adotadas pela coordenação e o Eng. Rodrigo pode revê-las; comparar uma viga inclinada com as chapas de reforço da alma (D-4371); conferir no Tekla a solda da viga com uma mesa só recortada.
