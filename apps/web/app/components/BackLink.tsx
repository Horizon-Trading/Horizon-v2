"use client";
import Link from "next/link";
import { useEffect, useSyncExternalStore } from "react";
import { backTarget, listKey } from "@/lib/feed";

const subscribe = () => () => undefined;  // read once; it cannot change while this page is open

export default function BackLink({ sample = false }: { sample?: boolean }) {
  const stored = useSyncExternalStore(subscribe, () => sessionStorage.getItem(listKey(sample)), () => null);
  const { href, name } = backTarget(stored, sample);
  return <Link className="inline-flex min-h-11 items-center text-blue-600 underline dark:text-blue-400" href={href}>{name}</Link>;
}

export function useRememberList(address: string, sample = false) {
  useEffect(() => { sessionStorage.setItem(listKey(sample), address); }, [address, sample]);
}
