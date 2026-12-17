import type { ReactNode } from "react";
import { LoaderCircle } from "lucide-react";
export function Note({
  children,
  error = false,
}: {
  children: ReactNode;
  error?: boolean;
}) {
  return (
    <div
      className={"note " + (error ? "error" : "")}
      role={error ? "alert" : "status"}
    >
      {children}
    </div>
  );
}
export function Busy() {
  return (
    <Note>
      <LoaderCircle className="animate-spin inline mr-2" />
      Loading…
    </Note>
  );
}
