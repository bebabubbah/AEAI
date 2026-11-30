import { execFileSync } from "node:child_process";
import path from "node:path";

export const ADMIN = { email: "e2e-admin@aeai-tests.dev", password: "e2e admin password 123" };

export default function globalSetup() {
  // Create (or reset) a staff account via the official CLI so tests can read answer keys.
  execFileSync("uv", ["run", "python", "-m", "app.cli", "create-admin", "--email", ADMIN.email, "--password", ADMIN.password, "--name", "E2E Admin"], {
    cwd: path.resolve(__dirname, "../../backend"),
    stdio: "inherit",
  });
}
