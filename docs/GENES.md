# Genome — three inherited bits

[Русский](GENES.ru.md)

Each organism holds the code G2 G1 G0 (G0 is the least-significant bit). This is a toy discrete genotype, not biological DNA.

| Bit | 0 | 1 |
|---|---|---|
| G0 sensitivity | range 32; diffusion field offset 8 | range 40; diffusion offset 0 |
| G1 turning | 1/8 random-bit condition* | 1/16 random-bit condition* |
| G2 division/hunt | threshold 200, no hunting trait | threshold 184, hunting trait |

*When the signal is unchanged, assuming uniform RNG bits. A falling signal causes a turn regardless of G1; a rising signal retains direction. Speed does not change.

| Code | Range | Field offset | Turn* | Division energy | Hunt trait |
|---|---:|---:|---:|---:|---|
| 000 | 32 | 8 | 1/8 | 200 | no |
| 001 | 40 | 0 | 1/8 | 200 | no |
| 010 | 32 | 8 | 1/16 | 200 | no |
| 011 | 40 | 0 | 1/16 | 200 | no |
| 100 | 32 | 8 | 1/8 | 184 | yes |
| 101 | 40 | 0 | 1/8 | 184 | yes |
| 110 | 32 | 8 | 1/16 | 184 | yes |
| 111 | 40 | 0 | 1/16 | 184 | yes |

Without diffusion, the maximum positive food signal is range minus wrapped Manhattan distance. With diffusion, the bilinearly interpolated field is reduced by the field offset (clamped at zero). Feeding contact range is unchanged. Hunting requires both G2=1 and the enabled hunting rule; threshold 184 still applies if hunting is disabled. Active hunting or enhanced sensitivity incurs one extra energy cost every fourth step when the ability-cost rule is enabled; costs are not additive. G1 has no extra cost.

Founders are initialized to 000, except every fourth living founder (UID 3, 7, …) receives 100 if hunting is enabled. These are not new mutations. On division the parent keeps its code; the offspring copies it with at most one bit inverted. Out of 16 mutation-control RNG-bit combinations, 13 preserve the code and one each flips G0/G1/G2 (nominal 81.25% and 6.25% each if uniform; realized frequencies may vary). Mutations can turn traits on or off.

A founder lineage is ancestry, not a genome. Different lineages may share a code and relatives may have different codes. Birth mutation is the change at an individual's own birth, not accumulated ancestral changes or a global mutation counter.

In the Russian UI use **Гены…** (Genes) in the main window, replay detail, or evolution window. Select any code in the read-only guide. Clicking a living individual shows its traits and birth change; the guide opened from that snapshot also uses its actual rule flags. In Evolution → Геномы select a code and the guide; the table counts living carriers, not lifetime births. The separate Graphs → Гены view counts carriers of each individual bit=1, so a single organism can appear in multiple curves. Missing fields in old CSVs are explicitly unknown.

Map highlighting (live or replay): **По линии** marks living relatives (cyan), **По геному** marks carriers of exactly the same code (blue), **Только особь** keeps only the white selection outline. Genome mode shows the living carrier count including the selected organism and number of distinct founders when known. Missing genotype data is never matched. No world commands are sent.

Try paired runs with identical seeds and only ability cost changed. Compare G0 carriers, hunters, population and hunger. Repeat with diffusion as one separate variable. No genome guarantees survival.
