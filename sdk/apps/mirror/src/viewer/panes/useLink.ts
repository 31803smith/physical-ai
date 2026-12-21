// Small hooks the panes share over the room's link. The link has one onChannels and one onServices slot, so the
// panes do not take them: they look at its lists once a second, which is plenty for topics that come and go.

import { useEffect, useState } from 'react';
import type { Channel, Link } from '../../link';

/** The link's topics (one channel each, by name) and its services' names, both sorted, kept up to date. */
export function useLinkLists(link: Link | undefined) {
  const [lists, setLists] = useState<{ topics: Channel[]; services: string[] }>({ topics: [], services: [] });
  useEffect(() => {
    if (!link) return;
    let key = '';
    const look = () => {
      const byTopic = new Map<string, Channel>();
      for (const channel of link.channels.values()) if (!byTopic.has(channel.topic)) byTopic.set(channel.topic, channel);
      const topics = [...byTopic.values()].sort((a, b) => a.topic.localeCompare(b.topic));
      const services = [...new Set([...link.services.values()].map((service) => service.name))].sort();
      const next = topics.map((c) => c.topic + ':' + c.schemaName).join('|') + '#' + services.join('|');
      if (next === key) return;
      key = next;
      setLists({ topics, services });
    };
    look();
    const timer = window.setInterval(look, 1000);
    return () => window.clearInterval(timer);
  }, [link]);
  return lists;
}

/** The newest message on `topic` while the pane is there, read through `read`. */
export function useTopic<T>(link: Link | undefined, topic: string, read: (message: unknown) => T, initial: T) {
  const [value, setValue] = useState<T>(initial);
  useEffect(() => {
    if (!link) return;
    return link.subscribe(topic, (message) => setValue(read(message)));
    // (read is a plain function of the message: a new one each render must not resubscribe)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [link, topic]);
  return value;
}

/** The time of day, to the second, as a note says when something was sent. */
export const clock = () => new Date().toLocaleTimeString('en-GB');
