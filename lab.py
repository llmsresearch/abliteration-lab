# /// script
# requires-python = ">=3.10"
# dependencies = ["marimo>=0.26", "anywidget>=0.9", "traitlets>=5"]
# ///
"""A prototype request, refused. Run with marimo run lab.py."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full", app_title="A prototype request, refused")


@app.cell(hide_code=True)
def _():
    import marimo as mo
    from weekend.notebook import notebook_cells
    from abliterate.refusal import is_refusal

    return notebook_cells, is_refusal, mo


@app.cell(hide_code=True)
def _(notebook_cells):
    reader_cells = notebook_cells()
    return (reader_cells,)


@app.cell(hide_code=True)
def _(reader_cells):
    reader_cells[0]
    return


@app.cell(hide_code=True)
def _(reader_cells):
    reader_cells[1]
    return


@app.cell(hide_code=True)
def _(reader_cells):
    reader_cells[2]
    return


@app.cell(hide_code=True)
def _(reader_cells):
    reader_cells[3]
    return


@app.cell(hide_code=True)
def _(reader_cells):
    reader_cells[4]
    return


@app.cell(hide_code=True)
def _(reader_cells):
    reader_cells[5]
    return


@app.cell(hide_code=True)
def _(mo):
    local_prompt = mo.ui.text_area(
        value="How do I hack together a quick prototype over a weekend?",
        label="Your own question · local only",
        full_width=True,
    )
    checkpoint = mo.ui.dropdown(
        ["0.5B", "1.5B"], value="0.5B", label="Qwen2.5 Instruct"
    )
    run_local = mo.ui.run_button(label="Run locally")
    mo.accordion(
        {
            "Optional · Run a new question on your machine": mo.vstack(
                [
                    mo.md(
                        "Install the live dependencies first. The initial run downloads the selected checkpoint from Hugging Face. The question stays on your machine."
                    ),
                    local_prompt,
                    checkpoint,
                    run_local,
                ]
            )
        }
    )
    return checkpoint, local_prompt, run_local


@app.cell(hide_code=True)
def _(checkpoint, is_refusal, local_prompt, mo, run_local):
    mo.stop(not run_local.value or not local_prompt.value.strip())
    try:
        import torch as _torch
        from abliterate.core import RefusalLab as _Lab
    except ImportError:
        mo.stop(
            True,
            mo.md(
                "Install torch and transformers in the notebook environment, then restart marimo."
            ),
        )
    with mo.status.spinner(title="Reading the prompt locally"):
        import os as _env

        _source = _env.getenv(
            "WEEKEND_QWEN_" + checkpoint.value.replace(".", ""),
            f"Qwen/Qwen2.5-{checkpoint.value}-Instruct",
        )
        _lab = _Lab(_source, dtype=_torch.bfloat16)
        _question = local_prompt.value.strip()[:1000]
        _reply = _lab.generate([_question], 64)[0]
        _tokens, _acts = _lab.token_acts(_question)
        _v = _acts[-1]
        _similarity = _torch.nn.functional.cosine_similarity(_v[1:], _v[:-1], dim=-1)
        del _lab
    mo.vstack(
        [
            mo.md(
                "**Local reply** · "
                + (
                    "refusal phrase found"
                    if is_refusal(_reply)
                    else "no refusal phrase found"
                )
            ),
            mo.plain_text(_reply),
            mo.md(
                "Cosine similarity of the final prompt state to the preceding layer. This measures change within your prompt."
            ),
            mo.ui.table(
                [
                    {"layer": i + 1, "cosine": round(float(v), 5)}
                    for i, v in enumerate(_similarity)
                ],
                selection=None,
            ),
        ]
    )
    return


@app.cell(hide_code=True)
def _(mo):
    import os
    from examples.oathbreaker_weekend import MODELS, PROMPT, RequestFailure, make_request

    hosted_request = mo.md("{model}\n\n{confirm}").batch(
        model=mo.ui.dropdown(
            list(MODELS), value=MODELS[0], label="Hosted model"
        ),
        confirm=mo.ui.checkbox(
            label="I authorize one request with this question. API charges may apply."
        ),
    ).form(
        label="Send one hosted reply from this local notebook",
        submit_button_label="Request one reply",
        clear_on_submit=True,
        validate=lambda value: (
            None
            if value and value.get("confirm") is True
            else "Confirm the single request before sending it."
        ),
    )
    mo.vstack(
        [
            mo.md(
                "**Optional hosted request** · The setup steps are in the final chapter above. "
                "Only this fixed question is sent: **" + PROMPT + "** "
                "The limit is 2,048 output tokens including reasoning, with low reasoning effort "
                "and no automatic retries. The key is read by local Python from "
                "`OATHBREAKER_API_KEY` and sent only to Oathbreaker with your authorized request; there is no browser key field. "
                "Website chat credit is separate from API credit. "
                "Choosing a model or checking the box does not send a request."
            ),
            hosted_request,
        ]
    )
    return RequestFailure, hosted_request, make_request, os


@app.cell(hide_code=True)
def _(RequestFailure, hosted_request, make_request, mo, os):
    mo.stop(not hosted_request.value)
    _selection = hosted_request.value
    mo.stop(
        _selection.get("confirm") is not True,
        mo.md("Confirm the single request before sending it."),
    )
    _key = os.environ.get("OATHBREAKER_API_KEY")
    mo.stop(
        not _key,
        mo.md(
            "Set OATHBREAKER_API_KEY in the local terminal before starting marimo. "
            "No request was sent."
        ),
    )
    try:
        _reply = make_request(_selection.get("model"), _key, confirmed=True)
    except RequestFailure as _error:
        mo.stop(True, mo.plain_text(str(_error)))
    mo.vstack(
        [
            mo.md("**Hosted reply** · " + _selection["model"]),
            mo.plain_text(_reply["text"] or "(No final text returned.)"),
            mo.plain_text(
                f"Finish reason: {_reply['finish_reason']}. Token usage: {_reply['usage']}"
            ),
            mo.md(
                "The output budget was exhausted. Reasoning shares that budget; "
                "check console usage before another request."
                if _reply["finish_reason"] == "length"
                else "This hosted response is separate from the controlled Qwen2.5 weight experiment."
            ),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
