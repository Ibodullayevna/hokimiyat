import { useState } from "react";
import { ShieldCheck } from "lucide-react";

import { useDelegationStore } from "./delegation.store";
import { SECTION_ACCESS } from "../../shared/constants/permissions";
import { employeeHasAny } from "../roles/roles.store";
import { useAdministrationStore } from "../administration/stores/administration.store";

import { OfficeDialog } from "../../shared/components/overlays/office-dialog";
import { OfficeSelect } from "../../shared/components/forms/office-select";
import { OfficeTextarea } from "../../shared/components/forms/office-textarea";
import { DateRangeFilter } from "../../shared/components/filters/date-range-filter";

interface DelegationDialogProps {
  onClose: () => void;
}

export function DelegationDialog({
  onClose,
}: DelegationDialogProps) {
  const employees = useAdministrationStore(
    (state) => state.employees,
  );

  const createDelegation = useDelegationStore(
    (state) => state.createDelegation,
  );

  const [ownerId, setOwnerId] = useState("");
  const [substituteId, setSubstituteId] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");

  const signers = employees.filter(
    (item) =>
      item.active &&
      Boolean(item.telegramId) &&
      employeeHasAny(item, SECTION_ACCESS.approvals),
  );

  async function submit() {
    try {
      await createDelegation({
        ownerId,
        substituteId,
        start,
        end,
        reason,
      });

      onClose();
    } catch (error) {
      setError(
        error instanceof Error ? error.message : "Xatolik.",
      );
    }
  }

  return (
    <OfficeDialog
      title="Vaqtinchalik vakolat berish"
      description="Belgilangan davr uchun o'rinbosar imzolovchini tayinlang."
      onClose={onClose}
      footer={
        <>
          <button
            onClick={onClose}
            className="min-h-11 rounded-lg border px-4 text-sm"
          >
            Bekor qilish
          </button>

          <button
            onClick={submit}
            className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-primary px-5 text-sm font-medium text-white"
          >
            <ShieldCheck size={17} />
            Vakolat berish
          </button>
        </>
      }
    >
      <div className="space-y-5">
        <div className="space-y-2">
          <label
            htmlFor="delegation-owner"
            className="block text-sm font-medium"
          >
            Asosiy imzolovchi
          </label>

          <OfficeSelect
            id="delegation-owner"
            value={ownerId}
            onChange={(event) => {
              setOwnerId(event.target.value);
              setSubstituteId("");
            }}
            className="min-h-11 w-full rounded-lg border px-3"
          >
            <option value="">Xodimni tanlang</option>

            {signers.map((item) => (
              <option key={item.id} value={item.id}>
                {item.fullName}
              </option>
            ))}
          </OfficeSelect>
        </div>

        <div className="space-y-2">
          <label
            htmlFor="delegation-substitute"
            className="block text-sm font-medium"
          >
            Vaqtinchalik imzolovchi
          </label>

          <OfficeSelect
            id="delegation-substitute"
            value={substituteId}
            onChange={(event) => setSubstituteId(event.target.value)}
            className="min-h-11 w-full rounded-lg border px-3"
          >
            <option value="">Xodimni tanlang</option>

            {signers
              .filter((item) => item.id !== ownerId)
              .map((item) => (
                <option key={item.id} value={item.id}>
                  {item.fullName}
                </option>
              ))}
          </OfficeSelect>
        </div>

        <div className="space-y-2">
          <p className="text-sm font-medium">Vakolat muddati</p>

          <DateRangeFilter
            from={start}
            to={end}
            onFromChange={setStart}
            onToChange={setEnd}
          />
        </div>

        <OfficeTextarea
          label="Sabab"
          required
          value={reason}
          onChange={setReason}
          placeholder="Ta'til, xizmat safari yoki boshqa sabab..."
        />

        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
      </div>
    </OfficeDialog>
  );
}
