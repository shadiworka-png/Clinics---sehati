import { RecordConsent } from "@/components/legal/RecordConsent";
import { PatientRecord } from "@/components/records/PatientRecord";

export default function RecordPage() {
  return (
    <RecordConsent>
      <PatientRecord />
    </RecordConsent>
  );
}
