import assert from "node:assert/strict";
import { afterEach, before, test } from "node:test";
import { JSDOM } from "jsdom";
import * as React from "react";
import { cleanup, render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Drawer } from "../src/components/ui/drawer";
import { Input } from "../src/components/ui/input";

function installDom() {
  const dom = new JSDOM("<!doctype html><html><body></body></html>", {
    url: "http://localhost/",
    pretendToBeVisual: true,
  });
  const { window } = dom;
  Object.assign(globalThis, {
    window,
    document: window.document,
    HTMLElement: window.HTMLElement,
    HTMLInputElement: window.HTMLInputElement,
    HTMLTextAreaElement: window.HTMLTextAreaElement,
    Node: window.Node,
    MutationObserver: window.MutationObserver,
    getComputedStyle: window.getComputedStyle.bind(window),
    KeyboardEvent: window.KeyboardEvent,
    Event: window.Event,
    InputEvent: window.InputEvent,
    MouseEvent: window.MouseEvent,
    FocusEvent: window.FocusEvent,
  });
  Object.defineProperty(globalThis, "navigator", {
    configurable: true,
    value: window.navigator,
  });
  const elementProto = window.HTMLElement.prototype as HTMLElement & {
    attachEvent?: () => void;
    detachEvent?: () => void;
  };
  elementProto.attachEvent ??= () => undefined;
  elementProto.detachEvent ??= () => undefined;
  (globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
}

function DrawerForm() {
  const [open, setOpen] = React.useState(true);
  const [reason, setReason] = React.useState("");
  const [notes, setNotes] = React.useState("");

  return (
    <Drawer open={open} onClose={() => setOpen(false)} title="Apply Leave">
      <Input label="Reason" value={reason} onChange={(event) => setReason(event.target.value)} />
      <label>
        Notes
        <textarea value={notes} onChange={(event) => setNotes(event.target.value)} />
      </label>
    </Drawer>
  );
}

before(() => {
  installDom();
});

afterEach(() => {
  cleanup();
});

test("drawer fields keep focus and the full value while the parent re-renders on each keystroke", async () => {
  const user = userEvent.setup({ document: window.document });
  const view = render(<DrawerForm />);

  const reason = view.getByLabelText("Reason");
  await user.click(reason);
  await user.type(reason, "sick");
  assert.equal((reason as HTMLInputElement).value, "sick");
  assert.equal(document.activeElement, reason);

  const notes = view.getByLabelText("Notes");
  await user.click(notes);
  await user.type(notes, "family");
  assert.equal((notes as HTMLTextAreaElement).value, "family");
  assert.equal(document.activeElement, notes);
});

test("escape still closes the drawer after the parent passes a fresh onClose", async () => {
  const user = userEvent.setup({ document: window.document });
  const view = render(<DrawerForm />);

  const reason = view.getByLabelText("Reason");
  await user.click(reason);
  await user.type(reason, "ok");
  await user.keyboard("{Escape}");

  assert.equal(view.queryByRole("dialog"), null);
});
