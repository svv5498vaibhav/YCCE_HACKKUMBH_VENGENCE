from typing import Annotated

from pydantic import AwareDatetime, StringConstraints

from api.schemas.documents import Document
from shared.contracts import Contract, Identifier

Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)]


class CaseFields(Contract):
    # Empty strings explicitly clear fields. Omitted PATCH fields stay unchanged.
    name: Text = ""
    speciesA: Text = ""
    livingRelativeB: Text = ""
    focalSpecies: Text = ""
    studyArea: Text = ""


class CaseView(Document, CaseFields):
    caseId: Identifier
    updatedAt: AwareDatetime


class Case(CaseView):
    ownerId: Identifier
    expiresAt: AwareDatetime
