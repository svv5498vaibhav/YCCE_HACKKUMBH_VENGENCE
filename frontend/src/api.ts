export interface ProjectInput {
  name: string;
  species: string;
  description: string;
}
export interface Project extends ProjectInput {
  id: string;
  created_at: string;
}
export interface Dataset {
  id: string;
  project_id: string;
  filename: string;
  source: string;
  format: string;
  sha256: string;
  size_bytes: number;
  attributes: {
    origin?: "observed" | "synthetic" | "unverified";
    label?: string;
    archived_at?: string;
    qc?: {
      status: string;
      checked_at: string;
      readiness: string;
      summary: Record<string, string | number>;
      warnings: string[];
      errors: string[];
      job_id: string;
    };
    species?: string;
    assembly?: string;
    licence?: string;
    query?: string;
    accession?: string;
    doi?: string;
    retrieved_at?: string;
    provider?: string;
    kind?: string;
    offset?: number;
    limit?: number;
  };
  created_at: string;
}
export interface SearchSpec {
  provider: string;
  kind: string;
  q: string;
  offset: number;
  limit: number;
}
export interface Results {
  records: Record<string, unknown>[];
  more: boolean;
  retrieved_at: string;
}
export const base =
  import.meta.env.VITE_API_URL ||
  (location.hostname === "localhost"
    ? "http://localhost:8000"
    : "http://127.0.0.1:8000");
export async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(base + path, { credentials: "include", ...options });
  } catch {
    throw new Error("Cannot reach the API. Check that the backend is running.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string"
        ? body.detail
        : Array.isArray(body?.detail)
          ? body.detail.map((d: { msg: string }) => d.msg).join(" ")
          : "Request failed. Check your inputs and try again.",
    );
  }
  return response.json();
}
export const api = {
  health: () => request<{ status: string; database: string }>("/health/ready"),
  projects: () => request<Project[]>("/api/projects"),
  project: (id: string) =>
    request<Project>("/api/projects/" + encodeURIComponent(id)),
  datasets: (archived = false) =>
    request<Dataset[]>("/api/datasets?archived=" + archived),
  dataset: (id: string) =>
    request<Dataset>("/api/datasets/" + encodeURIComponent(id)),
  action: (id: string, action: "validate" | "archive" | "restore") =>
    request<Dataset>(
      "/api/datasets/" +
        encodeURIComponent(id) +
        "/" +
        (action === "restore" ? "archive?restore=true" : action),
      { method: "POST" },
    ),
  download: (id: string) =>
    base + "/api/datasets/" + encodeURIComponent(id) + "/download",
  lookup: (s: SearchSpec) =>
    request<Results>(
      "/api/sources/" +
        s.provider +
        "?" +
        new URLSearchParams({
          q: s.q,
          kind: s.kind,
          offset: String(s.offset),
          limit: String(s.limit),
        }),
    ),
  acquire: (id: string, s: SearchSpec) =>
    request<Dataset>("/api/projects/" + id + "/acquire", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(s),
    }),
  create: (data: ProjectInput) =>
    request<Project>("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }),
  upload: (id: string, data: FormData, progress: (percent: number) => void) =>
    new Promise<Dataset>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.withCredentials = true;
      xhr.open(
        "POST",
        base + "/api/projects/" + encodeURIComponent(id) + "/datasets",
      );
      xhr.responseType = "json";
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable)
          progress(Math.floor((100 * e.loaded) / e.total));
      };
      xhr.onerror = () =>
        reject(Error("Upload interrupted. Check the API connection."));
      xhr.onload = () =>
        xhr.status === 201
          ? resolve(xhr.response)
          : reject(
              Error(
                typeof xhr.response?.detail === "string"
                  ? xhr.response.detail
                  : "Upload failed. Check the metadata and file.",
              ),
            );
      xhr.send(data);
    }),
};
