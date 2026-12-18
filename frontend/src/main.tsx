import { useEffect, useState, type ReactNode, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  NavLink,
  useLocation,
  useNavigate,
  useParams,
  Navigate,
} from "react-router-dom";
import {
  ArrowLeft,
  ArrowUpRight,
  BookOpen,
  ChevronRight,
  Database,
  Dna,
  FileChartColumn,
  FolderOpen,
  GitFork,
  Globe2,
  LayoutGrid,
  List,
  Menu,
  Network,
  PanelLeft,
  Plus,
  Scissors,
  Search,
  Sprout,
  HardDrive,
  Leaf,
} from "lucide-react";
import { api, request, type Dataset, type Project } from "./api";
import Modal from "./Modal";
import { Datasets, DatasetPage } from "./Datasets";
import { Genomics } from "./Genomics";
import { Evidence } from "./Evidence";
import { Population } from "./Population";
import { lazy, Suspense } from "react";
import Landscape from "./Landscape";
import "@fontsource-variable/inter";
import "./style.css";

const Ecology = lazy(() => import("./Ecology"));
const Reports = lazy(() => import("./Reports"));
const pages = [
  ["projects", "Projects", FolderOpen],
  ["datasets", "Datasets & QC", Database],
  ["genomics", "Comparative Genomics", Dna],
  ["crispr", "CRISPR", Scissors],
  ["population", "Population Genetics", Network],
  ["breeding", "Breeding & Rescue", GitFork],
  ["ecology", "Ecology & Climate", Globe2],
  ["reports", "Reports", FileChartColumn],
] as const;
const date = (v: string) =>
  new Date(v).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });

function Workspace() {
  const { pathname, search } = useLocation();
  const project =
    pathname.match(/^\/projects\/([\w-]+)$/)?.[1] ||
    new URLSearchParams(search).get("project");
  const suffix = project ? "?project=" + encodeURIComponent(project) : "";
  const current = pages.find(([slug]) => pathname.split("/")[1] === slug);
  const [menu, setMenu] = useState(false);
  const [guide, setGuide] = useState(false);
  const [database, setDatabase] = useState("");
  useEffect(() => {
    let active = true;
    const check = () =>
      api
        .health()
        .then((r) => {
          if (active) setDatabase(r.database);
        })
        .catch(() => {
          if (active) setDatabase("offline");
        });
    check();
    const timer = setInterval(check, 15000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [pathname]);
  return (
    <div className={menu ? "shell toggled" : "shell"}>
      <button
        className="scrim"
        aria-label="Close navigation"
        onClick={() => setMenu(false)}
      />
      <aside>
        <Link className="brand" to="/projects" onClick={() => setMenu(false)}>
          <Dna size={37} strokeWidth={2.2} />
          GeneArk
        </Link>
        <nav>
          {pages.map(([slug, label, Icon], i) => (
            <div key={slug}>
              {i === 0 && <h3>Workspace</h3>}
              {i === 2 && <h3>Analysis</h3>}
              {i === 7 && <h3>Outputs</h3>}
              <NavLink
                to={"/" + slug + (slug === "projects" ? "" : suffix)}
                onClick={() => setMenu(false)}
              >
                <Icon />
                {label}
              </NavLink>
            </div>
          ))}
        </nav>
        <div className="status">
          <HardDrive />
          <div>
            <strong>
              {database === "postgresql"
                ? "PostgreSQL"
                : database === "sqlite"
                  ? "Local workspace"
                  : "Workspace"}
            </strong>
            <small>
              <i
                className={database === "offline" || !database ? "gray" : ""}
              />
              {database === "offline"
                ? "API unavailable"
                : database
                  ? "API connected"
                  : "Connecting…"}
            </small>
          </div>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <header>
          <button
            className="icon"
            aria-label="Toggle navigation"
            onClick={() => setMenu(!menu)}
          >
            <PanelLeft className="desktop" />
            <Menu className="mobile" />
          </button>
          <span className="crumb">Workspace</span>
          <ChevronRight size={15} />
          <b>{current?.[1] ?? "Page"}</b>
          <button className="guide" onClick={() => setGuide(true)}>
            <BookOpen />
            Quick guide
          </button>
        </header>
        <main key={pathname + suffix}>
          {project &&
            current &&
            current[0] !== "projects" &&
            current[0] !== "reports" && (
              <div className="mb-4 flex gap-5">
                <Link to={"/reports" + suffix}>← Project dashboard</Link>
                <Link to={"/projects"}>All projects</Link>
              </div>
            )}
          <Routes>
            <Route path="/" element={<Navigate to="/projects" replace />} />
            <Route
              path="/projects"
              element={
                <Load get={overview}>
                  {([p, d]) => <Dashboard projects={p} datasets={d} />}
                </Load>
              }
            />
            <Route path="/projects/:id" element={<Detail />} />
            <Route
              path="/datasets"
              element={
                <Load get={overview}>
                  {([p, d]) => (
                    <Datasets
                      projects={p}
                      datasets={d}
                      id={project || undefined}
                    />
                  )}
                </Load>
              }
            />
            <Route path="/datasets/:id" element={<DatasetPage />} />
            <Route
              path="/genomics/:runId?"
              element={
                <Load get={overview}>
                  {([projects, datasets]) => (
                    <Genomics projects={projects} datasets={datasets} />
                  )}
                </Load>
              }
            />
            <Route
              path="/crispr"
              element={
                <Load get={overview}>
                  {([projects, datasets]) => (
                    <Evidence projects={projects} datasets={datasets} />
                  )}
                </Load>
              }
            />
            {["population", "breeding"].map((slug) => (
              <Route
                key={slug}
                path={"/" + slug}
                element={
                  <Load get={overview}>
                    {([projects, datasets]) => (
                      <Population
                        key={slug}
                        projects={projects}
                        datasets={datasets}
                        breeding={slug === "breeding"}
                      />
                    )}
                  </Load>
                }
              />
            ))}
            <Route
              path="/ecology"
              element={
                <Suspense fallback={<p>Loading ecology workspace…</p>}>
                  <Load get={overview}>
                    {([projects, datasets]) => (
                      <Ecology projects={projects} datasets={datasets} />
                    )}
                  </Load>
                </Suspense>
              }
            />
            <Route
              path="/reports"
              element={
                <Suspense fallback={<p>Loading reports…</p>}>
                  <Load get={api.projects}>
                    {(p) => <Reports projects={p} />}
                  </Load>
                </Suspense>
              }
            />
            <Route
              path="*"
              element={
                <Link to="/projects">Page not found. Return to projects</Link>
              }
            />
          </Routes>
        </main>
      </div>
      {guide && (
        <Modal title="Quick guide" close={() => setGuide(false)}>
          <ol className="list-decimal pl-5 space-y-4">
            <li>
              Choose <b>New project</b> and give your study a name. Species and
              description are optional.
            </li>
            <li>
              Open the project and select <b>Add dataset</b>. Record its source
              and choose a local file.
            </li>
            <li>
              Visit <b>Datasets & QC</b> to review file sizes and SHA-256
              checksums across projects.
            </li>
          </ol>
          <p className="mt-5">
            Open a dataset to review its quality checks, provenance and
            readiness. Archive keeps the original available for restoration.
          </p>
        </Modal>
      )}
    </div>
  );
}

async function overview(): Promise<[Project[], Dataset[]]> {
  const id = new URLSearchParams(location.search).get("project");
  if (!id || location.pathname === "/projects")
    return Promise.all([api.projects(), api.datasets()]);
  return [
    [await api.project(id)],
    await request<Dataset[]>(
      "/api/datasets?project_id=" + encodeURIComponent(id),
    ),
  ];
}
function Load<T>({
  get,
  children,
}: {
  get: () => Promise<T>;
  children: (data: T) => ReactNode;
}) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    get()
      .then((r) => {
        if (active) setData(r);
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [get]);
  if (error)
    return (
      <section className="empty panel" role="alert">
        <p>{error}</p>
        <button className="primary" onClick={() => location.reload()}>
          Retry
        </button>
        <Link to="/projects">Projects</Link>
      </section>
    );
  if (!data) return <p role="status">Loading workspace…</p>;
  return children(data);
}

function Dashboard({
  projects,
  datasets,
}: {
  projects: Project[];
  datasets: Dataset[];
}) {
  const [query, setQuery] = useState("");
  const [list, setList] = useState(false);
  const [create, setCreate] = useState(false);
  const matches = projects.filter((p) =>
    (p.name + " " + p.species)
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );
  const species = new Set(
    projects.map((p) => p.species.toLowerCase()).filter(Boolean),
  );
  const stats = [
    ["Total projects", projects.length, FolderOpen],
    ["Species", species.size, Leaf],
    ["Datasets", datasets.length, Database],
  ] as const;
  return (
    <>
      <section className="hero">
        <Landscape />
        <div className="relative">
          <h1>Projects</h1>
          <p>Manage your genetic rescue and rewilding studies.</p>
          <button className="primary" onClick={() => setCreate(true)}>
            <Plus />
            New project
          </button>
        </div>
      </section>
      <div className="stats">
        {stats.map(([label, value, Icon]) => (
          <div className="panel stat" key={label}>
            <span>
              <Icon size={23} />
            </span>
            <div>
              {label}
              <strong>{value}</strong>
            </div>
          </div>
        ))}
      </div>
      <section>
        <div className="toolbar">
          <h2>All projects</h2>
          <label className="search">
            <Search />
            <input
              type="search"
              aria-label="Search projects"
              placeholder="Search projects..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <div className="switch">
            {[LayoutGrid, List].map((Icon, i) => (
              <button
                key={i}
                aria-label={i ? "List view" : "Grid view"}
                aria-pressed={list === !!i}
                onClick={() => setList(!!i)}
              >
                <Icon />
              </button>
            ))}
          </div>
        </div>
        {!matches.length ? (
          <div className="empty panel">
            <div className="seed">
              <Sprout size={34} />
            </div>
            <h2>
              {projects.length ? "No matching projects" : "No projects yet"}
            </h2>
            <p>
              {projects.length
                ? "Try a different name or species."
                : "Create your first project to start organizing your research."}
            </p>
            {projects.length ? (
              <button onClick={() => setQuery("")}>Clear search</button>
            ) : (
              <button className="secondary" onClick={() => setCreate(true)}>
                <Plus />
                Create project
              </button>
            )}
          </div>
        ) : (
          <div className={list ? "rows" : "cards"}>
            {matches.map((p) => (
              <Link
                key={p.id}
                className="panel project"
                to={"/projects/" + p.id}
              >
                <FolderOpen />
                <div className="flex-1">
                  <h2>{p.name}</h2>
                  <p>{p.species}</p>
                </div>
                <small>{date(p.created_at)}</small>
                <ArrowUpRight />
              </Link>
            ))}
          </div>
        )}
      </section>
      {create && <Editor close={() => setCreate(false)} />}
    </>
  );
}

function Editor({ close }: { close: () => void }) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const title = "New project";
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError("");
    try {
      const name = String(form.get("name")).trim();
      if (!name) throw Error("Enter a project name.");
      const p = await api.create({
        name,
        species: String(form.get("species")),
        description: String(form.get("description")),
      });
      navigate("/projects/" + p.id);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }
  return (
    <Modal close={close} title={title} busy={busy}>
      <form onSubmit={submit}>
        <label>
          Project name
          <input
            name="name"
            required
            maxLength={120}
            placeholder="e.g. Alpine ibex recovery"
          />
        </label>
        <label>
          Species (optional)
          <input name="species" maxLength={150} placeholder="e.g. Capra ibex" />
        </label>
        <label>
          Description (optional)
          <textarea name="description" rows={4} maxLength={2000} />
        </label>
        {error && <p role="alert">{error}</p>}
        <div className="flex justify-end gap-5 mt-6">
          <button type="button" disabled={busy} onClick={close}>
            Cancel
          </button>
          <button className="primary" disabled={busy}>
            {busy ? "Saving…" : "Create project"}
          </button>
        </div>
      </form>
    </Modal>
  );
}

function Detail() {
  const { id } = useParams();
  return (
    <>
      <Link className="inline-flex gap-2 items-center mb-6" to="/projects">
        <ArrowLeft size={16} />
        All projects
      </Link>
      <Load get={() => Promise.all([api.project(id!), api.datasets()])}>
        {([project, datasets]) => (
          <>
            <section className="panel p-7 mb-8">
              <small>Created {date(project.created_at)}</small>
              <h1>{project.name}</h1>
              <em>{project.species}</em>
              <p className="mt-4 whitespace-pre-wrap">{project.description}</p>
              <Link
                className="primary inline-block mt-4"
                to={"/reports?project=" + project.id}
              >
                Project dashboard & reports →
              </Link>
            </section>
            <Datasets
              projects={[project]}
              datasets={datasets.filter((d) => d.project_id === project.id)}
              id={project.id}
            />
          </>
        )}
      </Load>
    </>
  );
}

const checkSession = () => request<{ locked: boolean }>("/session");
function Unlock() {
  const [error, fail] = useState("");
  return (
    <main>
      <form
        className="panel p-7"
        onSubmit={async (e) => {
          e.preventDefault();
          try {
            await request("/session", {
              method: "POST",
              headers: {
                "X-Workspace-Key": String(
                  new FormData(e.currentTarget).get("key"),
                ),
              },
            });
            location.reload();
          } catch (ex) {
            fail(String(ex));
          }
        }}
      >
        <h1>Unlock GeneArk</h1>
        <label>
          Workspace key
          <input type="password" name="key" required />
        </label>
        <button className="primary">Unlock</button>
        <p role="alert">{error}</p>
      </form>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <Load get={checkSession}>
      {(s) => (s.locked ? <Unlock /> : <Workspace />)}
    </Load>
  </BrowserRouter>,
);
