## 16/11/2026 — Edifício-modelo completo com os detalhes (01h30 UTC)

Pedido do Eng. Rodrigo (16/11/2026 00h34 UTC): «gere um modelo completo incluindo os detalhes em DXF padrão que já temos».

**O que mudou**
- `tools/exemplo_3d.py`: o muro M1 do exemplo ganhou o φ' do solo de fundação (30°, dado do exemplo); sem ele o
  cálculo do muro recusava e o detalhe não saía. `montar_muros` põe o detalhe do muro (aplicação P.6c4, arranjo do
  cálculo do MuroCalc, D-270) numa folha «Det. armadura dos muros» da Fundação.
- `exemplos/Edificio-exemplo-completo.estr` regravado.
- Emissão completa (fora do repositório): 12 pranchas A1 em DXF e PDF em
  `/mnt/project-files/estructo/exemplos/2026-11-16/`, pelo «Detalhar elementos» (26 detalhes) + muro + «Puxar
  detalhes» com continuação; nenhum aviso na emissão.

**Pendências (sem gerador de detalhe):** armação de vigas, viga protendida, lajes maciça/treliçada/nervurada, punção,
cortina (não há no modelo), planta de locação/fôrmas da Fundação. O muro ainda não está em `detalhar.TIPOS`.
