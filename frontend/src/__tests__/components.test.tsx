import React from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { StatusBadge } from "@/components/StatusBadge";
import { UploadModal } from "@/components/UploadModal";
import HomePage from "@/app/page";

describe("MindVault AI Frontend Components", () => {
  it("renders all processing status badges accurately", () => {
    const { rerender } = render(<StatusBadge status="uploaded" />);
    expect(screen.getByText("Uploaded")).toBeInTheDocument();

    rerender(<StatusBadge status="processing" />);
    expect(screen.getByText("Processing")).toBeInTheDocument();

    rerender(<StatusBadge status="indexed" />);
    expect(screen.getByText("Indexed")).toBeInTheDocument();

    rerender(<StatusBadge status="failed" />);
    expect(screen.getByText("Failed")).toBeInTheDocument();
  });

  it("renders landing page branding and primary CTAs", () => {
    render(<HomePage />);
    expect(screen.getByText("MindVault AI")).toBeInTheDocument();
    expect(screen.getByText(/Create Your Vault/i)).toBeInTheDocument();
    expect(screen.getByText(/Hybrid Semantic Search & RAG/i)).toBeInTheDocument();
  });

  it("renders UploadModal when open and hides when closed", () => {
    const onClose = vi.fn();
    const { rerender } = render(<UploadModal open={false} onClose={onClose} />);
    expect(screen.queryByText(/Upload Knowledge Resources/i)).not.toBeInTheDocument();

    rerender(<UploadModal open={true} onClose={onClose} />);
    expect(screen.getByText(/Upload Knowledge Resources/i)).toBeInTheDocument();
    expect(screen.getByText(/Select Files/i)).toBeInTheDocument();
  });
});
