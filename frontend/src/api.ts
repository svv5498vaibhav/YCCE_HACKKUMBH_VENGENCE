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
  created_at: string;
}
const base = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(base + path, options);
  } catch {
    throw new Error("Cannot reach the API. Check that the backend is running.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string"
        ? body.detail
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
  datasets: () => request<Dataset[]>("/api/datasets"),
  create: (data: ProjectInput) =>
    request<Project>("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }),
  upload: (id: string, data: FormData) =>
    request<Dataset>("/api/projects/" + encodeURIComponent(id) + "/datasets", {
      method: "POST",
      body: data,
    }),
};
