import { Settings } from 'lucide-react'
import { Card } from '../../components/Card'
import { EmptyState } from '../../components/EmptyState'
import { PageHeader } from '../../components/PageHeader'
import { strings } from '../../config/strings'

export function SettingsPage() {
  return (
    <>
      <PageHeader title={strings.settings.title} />
      <Card>
        <EmptyState icon={Settings} title={strings.settings.emptyTitle} text={strings.settings.emptyText} />
      </Card>
    </>
  )
}
