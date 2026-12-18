import { useEffect, useState } from "react";
import {
  Film,
  Tv,
  Search,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
} from "lucide-react";
import api from "@/lib/api";
import { useCache } from "@/contexts/CacheContext";
import LoadingSpinner from "@/components/LoadingSpinner";
import PageHeader from "@/components/PageHeader";
import Panel from "@/components/Panel";

interface MediaItem {
  id: number;
  title: string;
  year?: number;
  status: string;
  poster?: string;
  type: string;
}

const CACHE_TTL = 5 * 60 * 1000; // 5 minutes
const ITEMS_PER_PAGE = 24;

export default function Media() {
  const cache = useCache();

  const cachedSonarr = cache.get<MediaItem[]>("media_sonarr");
  const cachedRadarr = cache.get<MediaItem[]>("media_radarr");

  const [sonarrMedia, setSonarrMedia] = useState<MediaItem[]>(
    cachedSonarr || [],
  );
  const [radarrMedia, setRadarrMedia] = useState<MediaItem[]>(
    cachedRadarr || [],
  );
  const [loading, setLoading] = useState(!cachedSonarr && !cachedRadarr);
  const [activeTab, setActiveTab] = useState<"sonarr" | "radarr">("sonarr");
  const [search, setSearch] = useState("");
  const [currentPage, setCurrentPage] = useState(1);

  useEffect(() => {
    fetchMedia();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    setCurrentPage(1);
  }, [activeTab, search]);

  const fetchMedia = async () => {
    const sonarrStale = cache.isStale("media_sonarr", CACHE_TTL);
    const radarrStale = cache.isStale("media_radarr", CACHE_TTL);

    if (
      !sonarrStale &&
      !radarrStale &&
      sonarrMedia.length > 0 &&
      radarrMedia.length > 0
    ) {
      setLoading(false);
      return;
    }

    try {
      const [sonarrRes, radarrRes] = await Promise.all([
        sonarrStale
          ? api.get("/media/sonarr")
          : Promise.resolve({ data: { items: sonarrMedia } }),
        radarrStale
          ? api.get("/media/radarr")
          : Promise.resolve({ data: { items: radarrMedia } }),
      ]);

      setSonarrMedia(sonarrRes.data.items);
      setRadarrMedia(radarrRes.data.items);
      cache.set("media_sonarr", sonarrRes.data.items, CACHE_TTL);
      cache.set("media_radarr", radarrRes.data.items, CACHE_TTL);
    } catch (error) {
      console.error("Failed to fetch media:", error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <LoadingSpinner message="Loading media..." />;
  }

  const currentMedia = activeTab === "sonarr" ? sonarrMedia : radarrMedia;
  const filteredMedia = currentMedia.filter((item) =>
    item.title.toLowerCase().includes(search.toLowerCase()),
  );

  const totalItems = filteredMedia.length;
  const totalPages = Math.ceil(totalItems / ITEMS_PER_PAGE);
  const startIndex = (currentPage - 1) * ITEMS_PER_PAGE;
  const endIndex = startIndex + ITEMS_PER_PAGE;
  const paginatedMedia = filteredMedia.slice(startIndex, endIndex);

  const goToPage = (page: number) => {
    if (page >= 1 && page <= totalPages) {
      setCurrentPage(page);
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  const tabClass = (active: boolean) =>
    `adm-btn ${active ? "adm-btn-primary" : ""}`;

  const pageButton = "adm-btn !min-w-[32px] !px-0";

  return (
    <>
      <PageHeader
        icon={Film}
        title="Media Library"
        subtitle="Browse your Sonarr and Radarr media"
      />

      <Panel>
        <div className="flex flex-col md:flex-row md:items-center gap-3">
          <div className="flex gap-2">
            <button
              className={tabClass(activeTab === "sonarr")}
              onClick={() => setActiveTab("sonarr")}
            >
              <Tv /> Sonarr ({sonarrMedia.length})
            </button>
            <button
              className={tabClass(activeTab === "radarr")}
              onClick={() => setActiveTab("radarr")}
            >
              <Film /> Radarr ({radarrMedia.length})
            </button>
          </div>
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-theme-text-muted" />
            <input
              type="text"
              placeholder="Search media..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="adm-field !pl-9"
            />
          </div>
        </div>

        {totalItems > 0 && (
          <p className="text-xs text-theme-text-muted">
            Showing{" "}
            <span className="adm-num text-theme-text">
              {startIndex + 1}-{Math.min(endIndex, totalItems)}
            </span>{" "}
            of <span className="adm-num text-theme-text">{totalItems}</span>{" "}
            items
          </p>
        )}

        {paginatedMedia.length === 0 ? (
          <p className="text-center text-theme-text-muted py-10">
            No media found
          </p>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6 2xl:grid-cols-8 gap-3">
            {paginatedMedia.map((item) => (
              <div
                key={item.id}
                className="adm-metric bg-theme-bg border rounded-lg overflow-hidden flex flex-col"
              >
                {item.poster ? (
                  <img
                    src={item.poster}
                    alt={item.title}
                    className="w-full aspect-[2/3] object-cover bg-theme-bg-dark"
                    loading="lazy"
                  />
                ) : (
                  <div className="w-full aspect-[2/3] grid place-items-center bg-theme-bg-dark text-theme-text-muted">
                    <Film className="w-8 h-8" />
                  </div>
                )}
                <div className="p-2.5 space-y-1">
                  <h3 className="!text-[13px] text-theme-text line-clamp-2 leading-snug">
                    {item.title}
                  </h3>
                  {item.year && (
                    <p className="adm-num text-xs text-theme-text-muted">
                      {item.year}
                    </p>
                  )}
                  <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold capitalize border border-theme-border bg-theme-bg-hover text-theme-text-muted">
                    {item.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-center gap-1.5 flex-wrap">
            <button
              className={pageButton}
              onClick={() => goToPage(1)}
              disabled={currentPage === 1}
              title="First page"
            >
              <ChevronsLeft />
            </button>
            <button
              className={pageButton}
              onClick={() => goToPage(currentPage - 1)}
              disabled={currentPage === 1}
              title="Previous page"
            >
              <ChevronLeft />
            </button>
            {Array.from({ length: Math.min(5, totalPages) }, (_, i) => {
              let pageNum: number;
              if (totalPages <= 5 || currentPage <= 3) {
                pageNum = i + 1;
              } else if (currentPage >= totalPages - 2) {
                pageNum = totalPages - 4 + i;
              } else {
                pageNum = currentPage - 2 + i;
              }
              return (
                <button
                  key={pageNum}
                  className={`${pageButton} ${currentPage === pageNum ? "adm-btn-primary" : ""}`}
                  onClick={() => goToPage(pageNum)}
                >
                  {pageNum}
                </button>
              );
            })}
            <button
              className={pageButton}
              onClick={() => goToPage(currentPage + 1)}
              disabled={currentPage === totalPages}
              title="Next page"
            >
              <ChevronRight />
            </button>
            <button
              className={pageButton}
              onClick={() => goToPage(totalPages)}
              disabled={currentPage === totalPages}
              title="Last page"
            >
              <ChevronsRight />
            </button>
          </div>
        )}
      </Panel>
    </>
  );
}
