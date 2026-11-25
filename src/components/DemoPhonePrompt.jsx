import { useState } from "react";
import { guides as guidesCopy } from "../lib/copy";

const copy = guidesCopy.checkout.demoPhone;

/**
 * Demo mode stand-in for the STK push on the customer's phone. Whatever the user
 * picks is sent to the backend as a Daraja-shaped callback, so the booking moves
 * through the same states as a real M-Pesa payment.
 */
export default function DemoPhonePrompt({ amount, phone, onRespond, busy }) {
  const [pin, setPin] = useState("");
  const pinOk = /^\d{4}$/.test(pin);

  return (
    <div
      role="dialog"
      aria-label="Simulated M-Pesa prompt"
      className="mx-auto w-full max-w-[280px] rounded-[2rem] border-4 border-neutral-700 bg-neutral-900 p-3 shadow-2xl"
    >
      <div className="mx-auto mb-3 h-1.5 w-16 rounded-full bg-neutral-700" />
      <div className="rounded-2xl bg-white p-4 text-neutral-900">
        <p className="text-xs font-bold tracking-wide text-emerald-700">{copy.title}</p>
        <p className="mt-1 text-[11px] text-neutral-500">{phone}</p>
        <p className="mt-3 text-sm leading-snug">{copy.prompt(amount)}</p>
        {/* Not a <form>: this sits inside the checkout form, and forms can't nest. */}
        <div className="mt-3">
          <label className="sr-only" htmlFor="demo-pin">
            {copy.pinLabel}
          </label>
          <input
            id="demo-pin"
            type="password"
            inputMode="numeric"
            autoComplete="off"
            maxLength={4}
            value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                if (pinOk) onRespond("approve");
              }
            }}
            placeholder={copy.pinHint}
            className="w-full rounded border border-neutral-300 bg-white px-2 py-1.5 text-center tracking-[0.5em] text-neutral-900"
            autoFocus
            disabled={busy}
          />
          <div className="mt-3 flex justify-between text-sm font-semibold">
            <button type="button" className="px-2 py-1 text-neutral-600" onClick={() => onRespond("cancel")} disabled={busy}>
              {copy.cancel}
            </button>
            <button
              type="button"
              className="px-2 py-1 text-emerald-700 disabled:opacity-40"
              onClick={() => onRespond("approve")}
              disabled={!pinOk || busy}
            >
              {copy.send}
            </button>
          </div>
        </div>
      </div>
      <p className="mt-3 text-center text-[11px] text-neutral-400">
        {copy.simulate}{" "}
        <button type="button" className="underline" onClick={() => onRespond("insufficient_funds")} disabled={busy}>
          {copy.insufficient}
        </button>{" "}
        ·{" "}
        <button type="button" className="underline" onClick={() => onRespond("wrong_pin")} disabled={busy}>
          {copy.wrongPin}
        </button>
      </p>
    </div>
  );
}
