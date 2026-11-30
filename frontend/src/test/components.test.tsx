import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Phrase } from "@/components/arabic";
import { deleteAtCaret, insertAtCaret } from "@/components/arabic-keyboard";
import { Corrections } from "@/components/corrections";
import { ExerciseRenderer, Feedback } from "@/components/exercises";
import { ReviewBadge } from "@/components/ui";
import type { Exercise, GradeResult } from "@/lib/types";

const baseEx: Exercise = { id: 1, type: "multiple_choice", instruction: "Pick", payload: {}, hint_count: 0, skill_tags: [], difficulty: 1, points: 10, audio: null, review: { status: "awaiting_review", verified: false } };

describe("Arabic rendering", () => {
  it("marks Arabic with lang and dir and respects script choice", () => {
    const { rerender } = render(<Phrase arabic="شحالك" transliteration="shḥālak" translation="How are you?" script="both" />);
    const ar = screen.getByText("شحالك");
    expect(ar).toHaveAttribute("lang", "ar");
    expect(ar).toHaveAttribute("dir", "rtl");
    expect(screen.getByText("shḥālak")).toBeInTheDocument();
    rerender(<Phrase arabic="شحالك" transliteration="shḥālak" script="latin" />);
    expect(screen.queryByText("شحالك")).not.toBeInTheDocument();
    rerender(<Phrase arabic="شحالك" transliteration="shḥālak" script="arabic" />);
    expect(screen.queryByText("shḥālak")).not.toBeInTheDocument();
  });

  it("inserts and deletes Arabic at the caret without breaking characters", () => {
    expect(insertAtCaret(null, "شحا", "ل")).toEqual(["شحال", 4]);
    const el = document.createElement("textarea");
    el.value = "شحالك";
    el.setSelectionRange(2, 2);
    expect(insertAtCaret(el, "شحالك", "ـ")[0]).toBe("شحـالك");
    el.setSelectionRange(5, 5);
    expect(deleteAtCaret(el, "شحالك")).toEqual(["شحال", 4]);
  });
});

describe("Review badge", () => {
  it("shows for unverified content only", () => {
    const { rerender } = render(<ReviewBadge verified={false} />);
    expect(screen.getByText(/Awaiting native-speaker review/)).toBeInTheDocument();
    rerender(<ReviewBadge verified />);
    expect(screen.queryByText(/Awaiting/)).not.toBeInTheDocument();
  });
});

describe("Exercise renderers", () => {
  it("multiple choice produces an option_id response", () => {
    const onChange = vi.fn();
    render(<ExerciseRenderer exercise={{ ...baseEx, payload: { question: "Q?", options: [{ id: "a", text: "صباح النور", latn: "ṣabāḥ in-nūr" }, { id: "b", text: "مساء النور" }] } }} onChange={onChange} disabled={false} result={null} />);
    fireEvent.click(screen.getAllByRole("radio")[1]);
    expect(onChange).toHaveBeenCalledWith({ option_id: "b" });
  });

  it("word order produces ordered tokens from the tile bank", () => {
    const onChange = vi.fn();
    render(<ExerciseRenderer exercise={{ ...baseEx, type: "word_order", payload: { tiles: ["انت", "من", "وين"] } }} onChange={onChange} disabled={false} result={null} />);
    const bank = screen.getByTestId("tile-bank");
    fireEvent.click(bank.querySelectorAll("button")[1]);
    fireEvent.click(bank.querySelectorAll("button")[2]);
    fireEvent.click(bank.querySelectorAll("button")[0]);
    expect(onChange).toHaveBeenLastCalledWith({ tokens: ["من", "وين", "انت"] });
  });

  it("text answers accept Arabic with automatic direction", () => {
    const onChange = vi.fn();
    render(<ExerciseRenderer exercise={{ ...baseEx, type: "translation", payload: { source: { text: "Good evening", script: "en" }, target: "emirati" } }} onChange={onChange} disabled={false} result={null} />);
    const input = screen.getByLabelText("Your answer");
    expect(input).toHaveAttribute("dir", "auto");
    fireEvent.change(input, { target: { value: "مساء الخير" } });
    expect(onChange).toHaveBeenLastCalledWith({ text: "مساء الخير" });
  });
});

describe("Feedback", () => {
  const result: GradeResult = { verdict: "spelling_variant", passed: true, score: 1, message: "Correct, with a different spelling.", expected: [{ text: "أبا قهوة لو سمحت", script: "ar" }], explanation: "", diff: [], notes: ["Final ة (taa marbuta) is often written as ه in informal writing."], details: {}, xp: 10 };
  it("distinguishes spelling variants from errors and shows the model answer", () => {
    render(<Feedback result={result} exercise={baseEx} />);
    expect(screen.getByText("Spelling variant")).toBeInTheDocument();
    expect(screen.getByText("+10 XP")).toBeInTheDocument();
    expect(screen.getByText("Model answer")).toBeInTheDocument();
  });
  it("shows word-level diffs for wrong answers", () => {
    render(<Feedback result={{ ...result, verdict: "partial", passed: false, diff: [{ token: "أبا", status: "ok" }, { token: "سمت", status: "misspelled", expected: "سمحت" }] }} exercise={baseEx} />);
    expect(screen.getByText("Correct answer")).toBeInTheDocument();
    expect(screen.getByText("سمحت")).toBeInTheDocument();
  });
});

describe("Corrections", () => {
  it("renders every analysed token with its category", () => {
    render(<Corrections tokens={[{ text: "أريد", status: "msa" }, { text: "قهوه", status: "spelling_variant" }]} items={[{ type: "msa", severity: "suggestion", text: "أريد", suggestion: "أبا", message: "MSA form" }]} />);
    expect(screen.getByTitle("Formal Arabic (MSA)")).toBeInTheDocument();
    expect(screen.getByTitle("Accepted spelling variant")).toBeInTheDocument();
    expect(screen.getByText("MSA form")).toBeInTheDocument();
  });
});
