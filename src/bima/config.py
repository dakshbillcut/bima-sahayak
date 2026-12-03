"""Project configuration, read from environment or a .env file.

Every credential the project can use is declared here and every one of them is
optional. Nothing in the data-acquisition or claims-engine path needs a key:
the ombudsman corpus, the insurer documents and the deterministic engine all
work offline. Keys are needed only for the LLM arms of the experiments, and
the code should degrade to "that arm is unavailable" rather than crash, so
that a missing key never blocks the parts of the pipeline that do not need it.
"""
from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- paths -----------------------------------------------------------
    data_dir: Path = ROOT / "data"
    raw_dir: Path = ROOT / "data" / "raw"
    processed_dir: Path = ROOT / "data" / "processed"
    manifest_dir: Path = ROOT / "data" / "manifests"
    gold_dir: Path = ROOT / "data" / "gold"
    awards_db: Path = ROOT / "data" / "processed" / "awards.duckdb"

    # ---- LLM providers, all optional ------------------------------------
    # Needed for: A1 (deduction computation) LLM arms, A2 extraction ladder,
    # A3 LLM baselines, B2 LLM outcome prediction, B4 LLM-as-judge.
    anthropic_api_key: str | None = Field(None, description="Claude models")
    openai_api_key: str | None = Field(None, description="GPT models, optional comparison arm")
    google_api_key: str | None = Field(None, description="Gemini, optional comparison arm")
    together_api_key: str | None = Field(None, description="Cheap hosted open-weight inference")

    # ---- experiment tracking --------------------------------------------
    wandb_api_key: str | None = None
    wandb_project: str = "bima-sahayak"
    wandb_entity: str | None = None

    # ---- model hubs ------------------------------------------------------
    # Only needed for gated repos. The chosen ASR model
    # (vasista22/whisper-hindi-large-v2) and the encoder stack are ungated.
    hf_token: str | None = Field(None, description="Hugging Face, for gated datasets/models")

    # ---- local inference -------------------------------------------------
    vllm_base_url: str | None = Field(
        None, description="OpenAI-compatible endpoint for locally served open-weight models"
    )
    default_llm: str = "claude-opus-4-5"
    default_local_model: str = "Qwen/Qwen2.5-VL-7B-Instruct"

    # ---- crawler etiquette ----------------------------------------------
    crawl_delay_seconds: float = 1.0
    crawl_user_agent: str = (
        "bima-sahayak-research/0.1 (academic research; polite crawler)"
    )

    # ---- annotation ------------------------------------------------------
    label_studio_url: str = "http://localhost:8080"
    label_studio_token: str | None = None

    def available_providers(self) -> list[str]:
        """Which LLM arms can actually run. Used to skip, not fail."""
        present = []
        if self.anthropic_api_key:
            present.append("anthropic")
        if self.openai_api_key:
            present.append("openai")
        if self.google_api_key:
            present.append("google")
        if self.together_api_key:
            present.append("together")
        if self.vllm_base_url:
            present.append("vllm-local")
        return present

    def missing_for(self, experiment: str) -> list[str]:
        """What a given experiment still needs. Keeps the gaps explicit."""
        needs: dict[str, list[str]] = {
            "A1": ["anthropic_api_key"],
            "A2": ["anthropic_api_key"],
            "A3": [],                      # encoder ladder is fully local
            "B1": [],                      # BM25 + BGE-M3 are local
            "B2": [],                      # LR / LightGBM are local
            "B3": [],                      # local VLM LoRA
            "B4": ["anthropic_api_key"],
            "voice": [],                   # whisper-hindi-large-v2 is ungated
        }
        return [key for key in needs.get(experiment, []) if not getattr(self, key, None)]


settings = Settings()
