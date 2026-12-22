from dataclasses import dataclass


@dataclass(frozen=True)
class ProseParameters:
    distribution_level: int = 0
    lexical_mask: str = "explicit"
    thematic_naming: bool = False
    embedding: str = "isolated"


class UnsupportedParameterCombinationError(ValueError):
    pass


L0_PRESET        = ProseParameters(distribution_level=0, lexical_mask="explicit", thematic_naming=False, embedding="isolated")
L0_THEMED_PRESET = ProseParameters(distribution_level=0, lexical_mask="explicit", thematic_naming=True,  embedding="isolated")
L1_PRESET        = ProseParameters(distribution_level=1, lexical_mask="explicit", thematic_naming=True,  embedding="naturalised")
L2_PRESET        = ProseParameters(distribution_level=2, lexical_mask="masked",   thematic_naming=True,  embedding="naturalised")
L3_PRESET        = ProseParameters(distribution_level=3, lexical_mask="masked",   thematic_naming=True,  embedding="naturalised")
