
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Camera,
  House,
  Upload,
  CheckCircle2,
  Images,
} from "lucide-react";

import { api, getApiError } from "../../lib/api";

import {
  uploadCustomerGallery,
  getCustomerGalleryImage,
} from "../customers/customersApi";

type Props = {
  organizationId: string;
  customerId?: string | null;
  propertyId?: string | null;
  alt?: string;
  className?: string;
  mode?: "display" | "manage";
};

type GalleryPhoto = {
  id: string;
  created_at: string;
};

type GalleryResponse = {
  photos: GalleryPhoto[];
};

const MAX_FILE_SIZE = 5 * 1024 * 1024;

const ALLOWED_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
];

const FIVE_MINUTES = 5 * 60 * 1000;
const TEN_MINUTES = 10 * 60 * 1000;

/**
 * Convert a private image Blob into a reusable data URL.
 *
 * The resulting string is cached by React Query.
 * No temporary object URL needs to be created or revoked.
 */
function blobToDataUrl(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    if (!blob.type.startsWith("image/")) {
      reject(new Error("The server did not return an image."));
      return;
    }

    const reader = new FileReader();

    reader.onload = () => {
      if (typeof reader.result === "string") {
        resolve(reader.result);
      } else {
        reject(new Error("Unable to read the photograph."));
      }
    };

    reader.onerror = () => {
      reject(new Error("Unable to read the photograph."));
    };

    reader.readAsDataURL(blob);
  });
}

export default function EstimatePropertyPhoto({
  organizationId,
  customerId,
  propertyId,
  alt = "Property photograph",
  className = "",
  mode = "display",
}: Props) {
  const qc = useQueryClient();

  const [selectedFile, setSelectedFile] =
    useState<File | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const validProperty = Boolean(
    organizationId && customerId && propertyId
  );

  const galleryKey = [
    "m8-property-gallery",
    organizationId,
    customerId,
    propertyId,
  ] as const;

  // Shared gallery metadata query.
  const gallery = useQuery({
    queryKey: galleryKey,

    queryFn: async () => {
      const response = await api.get<GalleryResponse>(
        `/customers/${customerId}/properties/${propertyId}/gallery/`,
        {
          headers: {
            "X-Organization-ID": organizationId,
          },
        }
      );

      return response.data.photos;
    },

    enabled: validProperty,
    staleTime: FIVE_MINUTES,
    gcTime: TEN_MINUTES,
    retry: 1,
  });

  // The newest photo is used as the estimate thumbnail.
  const latestPhoto = gallery.data
    ?.slice()
    .sort((a, b) =>
      b.created_at.localeCompare(a.created_at)
    )[0];

  const latestPhotoId = latestPhoto?.id ?? null;

  // Shared image query: every instance uses the same key.
  const imageQuery = useQuery({
    queryKey: [
      "m8-property-image",
      organizationId,
      customerId,
      propertyId,
      latestPhotoId,
    ],

    queryFn: async () => {
      if (
        !customerId ||
        !propertyId ||
        !latestPhotoId
      ) {
        throw new Error("Property photograph is unavailable.");
      }

      const blob = await getCustomerGalleryImage(
        organizationId,
        customerId,
        propertyId,
        latestPhotoId
      );

      return blobToDataUrl(blob);
    },

    enabled: validProperty && Boolean(latestPhotoId),
    staleTime: FIVE_MINUTES,
    gcTime: TEN_MINUTES,
    retry: 1,
  });

  const imageUrl = imageQuery.data ?? null;

  async function uploadPhoto() {
    if (
      !validProperty ||
      !customerId ||
      !propertyId ||
      !selectedFile ||
      busy
    ) {
      return;
    }

    if (!ALLOWED_TYPES.includes(selectedFile.type)) {
      setError(
        "Please choose a JPG, PNG or WebP photograph."
      );
      return;
    }

    if (
      selectedFile.size === 0 ||
      selectedFile.size > MAX_FILE_SIZE
    ) {
      setError(
        "The photograph must be non-empty and no larger than 5 MB."
      );
      return;
    }

    setBusy(true);
    setError("");
    setMessage("");

    try {
      // Reuse the existing Customers/Properties gallery.
      await uploadCustomerGallery(
        organizationId,
        customerId,
        propertyId,
        [selectedFile]
      );

      setSelectedFile(null);

      // Make the new gallery photo visible in all instances.
      await qc.invalidateQueries({
        queryKey: galleryKey,
      });

      await qc.invalidateQueries({
        queryKey: [
          "customers",
          organizationId,
        ],
      });

      setMessage(
        "Property photograph uploaded successfully."
      );
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className={[
        "m8-photo-component",
        mode === "manage"
          ? "m8-photo-manage"
          : "m8-photo-display",
        className,
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <div className="m8-property-image">
        {imageUrl ? (
          <img src={imageUrl} alt={alt} />
        ) : (
          <span
            className="m8-property-image-placeholder"
            aria-label="No property photograph available"
          >
            <House size={24} strokeWidth={1.7} />
          </span>
        )}
      </div>

      {mode === "manage" && (
        <div className="m8-photo-controls">
          <strong>
            <Images size={15} />
            Property Gallery
          </strong>

          {!validProperty ? (
            <p className="m8-photo-help">
              Select a customer and property first
              to manage photographs.
            </p>
          ) : (
            <>
              <p className="m8-photo-help">
                Add a JPG, PNG or WebP photograph to
                this property's private gallery.
                The newest image will be shown
                in Estimates.
              </p>

              <div className="m8-photo-actions">
                <span className="m8-photo-count">
                  <Camera size={14} />
                  {gallery.data?.length ?? 0} photos
                </span>

                <label className="m8-photo-upload-label">
                  <Upload size={15} />
                  Choose Photo

                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    disabled={busy}
                    onChange={(event) => {
                      setSelectedFile(
                        event.target.files?.[0] ?? null
                      );

                      setError("");
                      setMessage("");

                      event.target.value = "";
                    }}
                  />
                </label>
              </div>

              {selectedFile && (
                <div className="m8-photo-selection">
                  <span title={selectedFile.name}>
                    {selectedFile.name}
                  </span>

                  <button
                    type="button"
                    className="m8-photo-save"
                    disabled={busy}
                    onClick={() => void uploadPhoto()}
                  >
                    {busy
                      ? "Uploading..."
                      : "Upload Photo"}
                  </button>
                </div>
              )}

              {gallery.isPending && (
                <p className="m8-photo-help">
                  Loading property photographs...
                </p>
              )}

              {gallery.isError && (
                <p
                  className="m8-photo-error"
                  role="alert"
                >
                  {getApiError(gallery.error)}
                </p>
              )}

              {imageQuery.isError && (
                <p
                  className="m8-photo-error"
                  role="alert"
                >
                  Unable to display the gallery photograph.
                </p>
              )}

              {message && (
                <p
                  className="m8-photo-success"
                  role="status"
                >
                  <CheckCircle2 size={14} />
                  {message}
                </p>
              )}

              {error && (
                <p
                  className="m8-photo-error"
                  role="alert"
                >
                  {error}
                </p>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
