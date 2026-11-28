from pydantic import BaseModel, Field, field_validator

class Livre(BaseModel):
    isbn: str = Field(..., min_length=10, max_length=17)
    titre: str = Field(..., min_length=1)
    auteur: str = Field(..., min_length=1)
    categorie: str = Field(..., min_length=1)
    prix: float = Field(..., gt=0, description="Le prix doit être strictement positif")
    stock: int = Field(..., ge=0, description="Le stock ne peut pas être négatif")
    note: float = Field(..., ge=0, le=5)
    date_collecte: str

    @field_validator("isbn")
    @classmethod
    def nettoyer_isbn(cls, v: str) -> str:
        return v.replace("-", "").strip()
