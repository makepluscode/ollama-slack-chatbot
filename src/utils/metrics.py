"""Performance metrics utilities."""

from typing import Any, Optional


def format_performance_metrics(metadata: dict[str, Any]) -> str:
    """Format Ollama performance metrics for display.

    Args:
        metadata: Response metadata from Ollama.

    Returns:
        Formatted performance metrics string.
    """
    if not metadata:
        return ""

    lines = []

    # Extract timing information (convert from nanoseconds to seconds)
    total_duration = metadata.get("total_duration", 0)
    load_duration = metadata.get("load_duration", 0)
    prompt_eval_duration = metadata.get("prompt_eval_duration", 0)
    eval_duration = metadata.get("eval_duration", 0)

    # Extract token counts
    prompt_eval_count = metadata.get("prompt_eval_count", 0)
    eval_count = metadata.get("eval_count", 0)

    # Model info
    model = metadata.get("model", "unknown")

    lines.append("\n\n📊 **성능 지표**")
    lines.append("```")

    # Total time
    if total_duration > 0:
        total_sec = total_duration / 1e9
        lines.append(f"⏱️  전체 시간: {total_sec:.2f}초")

    # Model load time (if applicable)
    if load_duration > 0:
        load_sec = load_duration / 1e9
        lines.append(f"📥 모델 로드: {load_sec:.3f}초")

    # Prompt processing (encoding)
    if prompt_eval_duration > 0 and prompt_eval_count > 0:
        prompt_sec = prompt_eval_duration / 1e9
        prompt_tokens_per_sec = prompt_eval_count / prompt_sec if prompt_sec > 0 else 0
        lines.append(
            f"🔤 프롬프트 처리 (인코딩): {prompt_sec:.3f}초 "
            f"({prompt_eval_count} 토큰, {prompt_tokens_per_sec:.0f} t/s)"
        )

    # Response generation (decoding)
    if eval_duration > 0 and eval_count > 0:
        eval_sec = eval_duration / 1e9
        tokens_per_sec = eval_count / eval_sec if eval_sec > 0 else 0
        lines.append(
            f"✍️  응답 생성 (디코딩): {eval_sec:.3f}초 "
            f"({eval_count} 토큰, {tokens_per_sec:.0f} t/s)"
        )

    # Model name
    lines.append(f"🤖 모델: {model}")

    lines.append("```")

    return "\n".join(lines)


def extract_performance_summary(metadata: dict[str, Any]) -> Optional[dict[str, float]]:
    """Extract performance metrics as a dictionary.

    Args:
        metadata: Response metadata from Ollama.

    Returns:
        Dictionary with performance metrics in seconds.
    """
    if not metadata:
        return None

    total_duration = metadata.get("total_duration", 0)
    prompt_eval_duration = metadata.get("prompt_eval_duration", 0)
    eval_duration = metadata.get("eval_duration", 0)
    load_duration = metadata.get("load_duration", 0)

    return {
        "total_time": total_duration / 1e9 if total_duration > 0 else 0,
        "prompt_time": prompt_eval_duration / 1e9 if prompt_eval_duration > 0 else 0,
        "generation_time": eval_duration / 1e9 if eval_duration > 0 else 0,
        "load_time": load_duration / 1e9 if load_duration > 0 else 0,
        "prompt_tokens": metadata.get("prompt_eval_count", 0),
        "generated_tokens": metadata.get("eval_count", 0),
    }
